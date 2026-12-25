from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.core.ws_manager import control_tower_hub
from app.models.auth import User
from app.models.finance import Expense
from app.models.operations import Approval, ApprovalHistory
from app.models.projects import Project, Site
from app.models.resources import PurchaseOrder
from app.models.workforce import WorkforceRequirement
from app.services.allocation_engine import execute_allocation
from app.services.audit import emit_notification, generate_code, log_audit

router = APIRouter(prefix="/approvals", tags=["Approvals & Decision Workflow"])


class ApprovalCreate(BaseModel):
    request_type: str
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=4)
    project_id: Optional[str] = None
    site_id: Optional[str] = None
    financial_impact: Decimal = Field(default=Decimal("0.00"))
    operational_impact: Dict[str, Any] = Field(default_factory=dict)
    supporting_explanation: Optional[str] = None
    execution_payload: Dict[str, Any] = Field(default_factory=dict)


class ApprovalDecision(BaseModel):
    status: str  # UNDER_REVIEW, APPROVED, REJECTED
    decision_notes: Optional[str] = None


@router.get("")
def list_approvals(
    status: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("approvals:read")),
    db: Session = Depends(get_db),
):
    q = (
        select(Approval)
        .options(joinedload(Approval.history))
        .where(Approval.organization_id == ctx.organization_id)
    )
    if status:
        q = q.where(Approval.status == status.upper())
    rows = db.execute(q.order_by(Approval.created_at.desc())).unique().scalars().all()
    users = {u.id: u.full_name for u in db.execute(select(User).where(User.organization_id == ctx.organization_id)).scalars().all()}
    projects = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    return [
        {
            "id": a.id,
            "request_code": a.request_code,
            "request_type": a.request_type,
            "title": a.title,
            "description": a.description,
            "project_id": a.project_id,
            "project_name": projects.get(a.project_id, "") if a.project_id else "",
            "site_name": sites.get(a.site_id, "") if a.site_id else "",
            "requester_name": users.get(a.requester_id, "System"),
            "approver_name": users.get(a.approver_id, "") if a.approver_id else None,
            "financial_impact": float(a.financial_impact),
            "operational_impact": a.operational_impact_json,
            "supporting_explanation": a.supporting_explanation,
            "status": a.status,
            "decision_notes": a.decision_notes,
            "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            "created_at": a.created_at.isoformat(),
            "history": [
                {
                    "from_status": h.from_status,
                    "to_status": h.to_status,
                    "actor_name": users.get(h.actor_id, "System"),
                    "notes": h.notes,
                    "created_at": h.created_at.isoformat(),
                }
                for h in sorted(a.history, key=lambda x: x.created_at)
            ],
        }
        for a in rows
    ]


@router.post("", status_code=201)
def create_approval(
    payload: ApprovalCreate,
    ctx: AuthContext = Depends(require_permissions("approvals:create")),
    db: Session = Depends(get_db),
):
    ap = Approval(
        organization_id=ctx.organization_id,
        request_code=generate_code("APR"),
        request_type=payload.request_type.upper(),
        title=payload.title,
        description=payload.description,
        project_id=payload.project_id,
        site_id=payload.site_id,
        requester_id=ctx.user.id,
        financial_impact=payload.financial_impact,
        operational_impact_json=payload.operational_impact,
        supporting_explanation=payload.supporting_explanation,
        execution_payload_json=payload.execution_payload,
        status="REQUESTED",
    )
    db.add(ap)
    db.flush()
    db.add(ApprovalHistory(approval_id=ap.id, from_status=None, to_status="REQUESTED", actor_id=ctx.user.id, notes="Created management decision request."))
    log_audit(db, "APPROVAL_REQUESTED", "approval", ap.id, {"code": ap.request_code, "type": ap.request_type, "financial_impact": float(ap.financial_impact)}, ctx=ctx)
    emit_notification(
        db,
        organization_id=ctx.organization_id,
        title=f"Approval Needed: {ap.title}",
        message=f"{ap.request_code} · Est. impact ₹{ap.financial_impact:,.0f}",
        severity="WARNING",
        category="APPROVAL",
        target_role="OWNER_DIRECTOR",
        link_url="/approvals",
    )
    db.commit()
    return {"id": ap.id, "request_code": ap.request_code, "status": ap.status}


@router.post("/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    payload: ApprovalDecision,
    ctx: AuthContext = Depends(require_permissions("approvals:decide")),
    db: Session = Depends(get_db),
):
    ap = db.get(Approval, approval_id)
    if not ap or ap.organization_id != ctx.organization_id:
        raise HTTPException(404, "Approval request not found")

    target_status = payload.status.upper()
    if target_status not in ("UNDER_REVIEW", "APPROVED", "REJECTED"):
        raise HTTPException(400, "Status must be UNDER_REVIEW, APPROVED, or REJECTED")
    if ap.status in ("APPROVED", "REJECTED"):
        raise HTTPException(409, f"Approval already finalized as {ap.status}")

    old_status = ap.status
    ap.status = target_status
    ap.decision_notes = payload.decision_notes
    execution_result = None

    if target_status in ("APPROVED", "REJECTED"):
        ap.approver_id = ctx.user.id
        ap.decided_at = datetime.now(timezone.utc)

    # Atomic domain execution upon approval!
    if target_status == "APPROVED":
        ep = ap.execution_payload_json or {}
        if ap.request_type == "PURCHASE_REQUEST" and ep.get("purchase_order_id"):
            po = db.get(PurchaseOrder, ep["purchase_order_id"])
            if po:
                po.status = "APPROVED"
                po.approval_id = ap.id
                execution_result = {"purchase_order": po.po_number, "status": "APPROVED"}
        elif ap.request_type == "EXPENSE_APPROVAL" and ep.get("expense_id"):
            exp = db.get(Expense, ep["expense_id"])
            if exp:
                exp.status = "APPROVED"
                exp.approved_by_id = ctx.user.id
                exp.approval_id = ap.id
                execution_result = {"expense_voucher": exp.voucher_number, "status": "APPROVED"}
        elif ap.request_type == "BUDGET_INCREASE" and ep.get("project_id") and ep.get("amount"):
            proj = db.get(Project, ep["project_id"])
            if proj:
                proj.approved_budget += Decimal(str(ep["amount"]))
                execution_result = {"project": proj.name, "new_approved_budget": float(proj.approved_budget)}
        elif ap.request_type == "WORKFORCE_ALLOCATION" and ep.get("requirement_id") and ep.get("worker_ids"):
            req = db.get(WorkforceRequirement, ep["requirement_id"])
            if req:
                try:
                    execution_result = execute_allocation(
                        db, req, ep["worker_ids"], ctx, allow_transfer=bool(ep.get("allow_transfer", True)), approval_id=ap.id
                    )
                except ValueError as exc:
                    db.rollback()
                    raise HTTPException(409, f"Cannot execute approved allocation: {exc}")

    db.add(ApprovalHistory(approval_id=ap.id, from_status=old_status, to_status=target_status, actor_id=ctx.user.id, notes=payload.decision_notes))
    log_audit(db, f"APPROVAL_{target_status}", "approval", ap.id, {"code": ap.request_code, "execution": execution_result}, ctx=ctx)
    emit_notification(
        db,
        organization_id=ctx.organization_id,
        title=f"{ap.request_code} {target_status}",
        message=ap.title,
        severity="SUCCESS" if target_status == "APPROVED" else "INFO",
        category="APPROVAL",
        link_url="/approvals",
    )
    db.commit()

    control_tower_hub.broadcast_sync(
        channel="approvals",
        event_type=f"APPROVAL_{target_status}",
        payload={"request_code": ap.request_code, "title": ap.title, "financial_impact": float(ap.financial_impact)},
    )
    return {"id": ap.id, "status": ap.status, "execution": execution_result}
