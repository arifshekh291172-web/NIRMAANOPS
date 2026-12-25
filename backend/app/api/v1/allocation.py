from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.operations import Approval, ApprovalHistory
from app.models.projects import Project, Site
from app.models.workforce import Shift, Skill, Worker, WorkforceAssignment, WorkforceRequirement
from app.services.allocation_engine import DEFAULT_WEIGHTS, execute_allocation, recommend_workers
from app.services.audit import generate_code, log_audit

router = APIRouter(prefix="/allocation", tags=["Smart Workforce Allocation"])


class RequirementCreate(BaseModel):
    project_id: str
    site_id: str
    skill_id: str
    shift_id: str
    required_count: int = Field(ge=1, le=100)
    min_experience_years: Decimal = Field(default=Decimal("1.5"), ge=0)
    max_daily_wage: Optional[Decimal] = Field(default=None, ge=0)
    start_date: date
    end_date: date
    priority: str = "HIGH"
    notes: Optional[str] = None


class RecommendRequest(BaseModel):
    requirement_id: str
    weights: Optional[Dict[str, float]] = None
    limit: int = Field(default=15, ge=1, le=50)
    include_assigned: bool = True


class ApproveAllocationRequest(BaseModel):
    requirement_id: str
    worker_ids: List[str] = Field(min_length=1)
    allow_transfer: bool = True
    submit_for_approval_only: bool = False


@router.get("/requirements")
def list_requirements(
    status: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("allocation:read")),
    db: Session = Depends(get_db),
):
    q = select(WorkforceRequirement).where(WorkforceRequirement.organization_id == ctx.organization_id)
    if status:
        q = q.where(WorkforceRequirement.status == status)
    reqs = db.execute(q.order_by(WorkforceRequirement.created_at.desc())).scalars().all()
    projects = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    skills = {sk.id: sk.name for sk in db.execute(select(Skill)).scalars().all()}
    shifts = {sh.id: sh.name for sh in db.execute(select(Shift)).scalars().all()}

    return [
        {
            "id": r.id,
            "project_id": r.project_id,
            "project_name": projects.get(r.project_id, ""),
            "site_id": r.site_id,
            "site_name": sites.get(r.site_id, ""),
            "skill_id": r.skill_id,
            "skill_name": skills.get(r.skill_id, ""),
            "shift_id": r.shift_id,
            "shift_name": shifts.get(r.shift_id, ""),
            "required_count": r.required_count,
            "filled_count": r.filled_count,
            "open_count": max(r.required_count - r.filled_count, 0),
            "min_experience_years": float(r.min_experience_years),
            "max_daily_wage": float(r.max_daily_wage) if r.max_daily_wage is not None else None,
            "start_date": r.start_date.isoformat(),
            "end_date": r.end_date.isoformat(),
            "priority": r.priority,
            "status": r.status,
            "notes": r.notes,
        }
        for r in reqs
    ]


@router.get("/default-weights")
def get_default_weights(ctx: AuthContext = Depends(require_permissions("allocation:read"))):
    return DEFAULT_WEIGHTS


@router.post("/requirements", status_code=201)
def create_requirement(
    payload: RequirementCreate,
    ctx: AuthContext = Depends(require_permissions("allocation:write")),
    db: Session = Depends(get_db),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(400, "End date must be on or after start date.")
    req = WorkforceRequirement(
        organization_id=ctx.organization_id,
        project_id=payload.project_id,
        site_id=payload.site_id,
        skill_id=payload.skill_id,
        shift_id=payload.shift_id,
        requested_by_id=ctx.user.id,
        required_count=payload.required_count,
        min_experience_years=payload.min_experience_years,
        max_daily_wage=payload.max_daily_wage,
        start_date=payload.start_date,
        end_date=payload.end_date,
        priority=payload.priority.upper(),
        status="OPEN",
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    log_audit(db, "WORKFORCE_REQUIREMENT_CREATED", "workforce_requirement", req.id, {"count": req.required_count}, ctx=ctx)
    db.commit()
    return {"id": req.id, "status": req.status}


@router.post("/recommend")
def get_recommendations(
    payload: RecommendRequest,
    ctx: AuthContext = Depends(require_permissions("allocation:read")),
    db: Session = Depends(get_db),
):
    req = db.get(WorkforceRequirement, payload.requirement_id)
    if not req or req.organization_id != ctx.organization_id:
        raise HTTPException(404, "Workforce requirement not found")
    return recommend_workers(
        db,
        req,
        weights=payload.weights,
        limit=payload.limit,
        include_assigned=payload.include_assigned,
    )


@router.post("/approve")
def approve_and_execute(
    payload: ApproveAllocationRequest,
    ctx: AuthContext = Depends(require_permissions("allocation:write")),
    db: Session = Depends(get_db),
):
    req = db.get(WorkforceRequirement, payload.requirement_id)
    if not req or req.organization_id != ctx.organization_id:
        raise HTTPException(404, "Workforce requirement not found")

    # If user lacks allocation:approve OR explicitly requests approval queue routing
    if payload.submit_for_approval_only or not ctx.has("allocation:approve"):
        site = db.get(Site, req.site_id)
        skill = db.get(Skill, req.skill_id)
        duration = max((req.end_date - req.start_date).days + 1, 1)
        est_cost = Decimal("0.00")
        worker_names = []
        for wid in payload.worker_ids:
            w = db.get(Worker, wid)
            if w:
                est_cost += Decimal(str(w.daily_wage)) * Decimal(str(duration))
                worker_names.append(w.full_name)
        appr = Approval(
            organization_id=ctx.organization_id,
            request_code=generate_code("APR"),
            request_type="WORKFORCE_ALLOCATION",
            title=f"Allocate {len(worker_names)} {skill.name if skill else 'Worker'}(s) → {site.name if site else 'Site'}",
            description=f"Candidates: {', '.join(worker_names)}",
            project_id=req.project_id,
            site_id=req.site_id,
            requester_id=ctx.user.id,
            financial_impact=est_cost,
            operational_impact_json={"headcount": len(worker_names), "duration_days": duration, "workers": worker_names},
            supporting_explanation="Generated by Smart Workforce Allocation Engine with explainable weighted scoring.",
            execution_payload_json={
                "requirement_id": req.id,
                "worker_ids": payload.worker_ids,
                "allow_transfer": payload.allow_transfer,
            },
            status="REQUESTED",
        )
        db.add(appr)
        db.flush()
        db.add(ApprovalHistory(approval_id=appr.id, from_status=None, to_status="REQUESTED", actor_id=ctx.user.id, notes="Submitted from Smart Allocation Engine."))
        db.commit()
        return {"mode": "submitted_for_approval", "approval_id": appr.id, "request_code": appr.request_code}

    try:
        res = execute_allocation(db, req, payload.worker_ids, ctx, allow_transfer=payload.allow_transfer)
        db.commit()
        return {"mode": "executed", **res}
    except ValueError as exc:
        db.rollback()
        raise HTTPException(409, str(exc))


@router.get("/assignments")
def list_active_assignments(
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("allocation:read")),
    db: Session = Depends(get_db),
):
    q = select(WorkforceAssignment).where(WorkforceAssignment.status == "ACTIVE")
    if project_id:
        q = q.where(WorkforceAssignment.project_id == project_id)
    rows = db.execute(q.order_by(WorkforceAssignment.created_at.desc()).limit(150)).scalars().all()
    workers = {w.id: w for w in db.execute(select(Worker).where(Worker.organization_id == ctx.organization_id)).scalars().all()}
    projects = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    shifts = {sh.id: sh.name for sh in db.execute(select(Shift)).scalars().all()}
    return [
        {
            "id": a.id,
            "worker_code": workers[a.worker_id].worker_code if a.worker_id in workers else "",
            "worker_name": workers[a.worker_id].full_name if a.worker_id in workers else "",
            "project_name": projects.get(a.project_id, ""),
            "site_name": sites.get(a.site_id, ""),
            "shift_name": shifts.get(a.shift_id, ""),
            "start_date": a.start_date.isoformat(),
            "end_date": a.end_date.isoformat(),
            "daily_wage_agreed": float(a.daily_wage_agreed),
            "status": a.status,
        }
        for a in rows
        if a.worker_id in workers
    ]
