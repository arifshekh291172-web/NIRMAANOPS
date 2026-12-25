from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.finance import Budget, Expense, Funding, Payment
from app.models.operations import Approval, ApprovalHistory
from app.models.projects import Project, Site
from app.services.audit import generate_code, log_audit
from app.services.finance import compute_portfolio_financials

router = APIRouter(prefix="/finance", tags=["Financial Intelligence"])


class ExpenseCreate(BaseModel):
    project_id: str
    site_id: Optional[str] = None
    category: str
    vendor: Optional[str] = None
    description: str = Field(min_length=3)
    amount: Decimal = Field(gt=0)
    expense_date: date
    is_estimated: bool = False


class PaymentCreate(BaseModel):
    project_id: str
    direction: str  # CLIENT_INFLOW, VENDOR_OUTFLOW, PAYROLL_OUTFLOW
    counterparty: str
    amount: Decimal = Field(gt=0)
    due_date: date
    method: str = "NEFT/RTGS"
    notes: Optional[str] = None


class BudgetUpsert(BaseModel):
    project_id: str
    category: str
    approved_amount: Decimal = Field(ge=0)
    planned_to_date: Decimal = Field(default=Decimal("0.00"), ge=0)
    fiscal_period: str = "FY2026-27"


@router.get("/summary")
def get_financial_summary(
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
):
    return compute_portfolio_financials(db, ctx.organization_id, project_id=project_id)


@router.get("/expenses")
def list_expenses(
    project_id: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    include_estimated: bool = Query(True),
    ctx: AuthContext = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
):
    q = select(Expense).where(Expense.organization_id == ctx.organization_id)
    if project_id:
        q = q.where(Expense.project_id == project_id)
    if category:
        q = q.where(Expense.category == category.upper())
    if status:
        q = q.where(Expense.status == status.upper())
    if not include_estimated:
        q = q.where(Expense.is_estimated == False)
    rows = db.execute(q.order_by(Expense.expense_date.desc()).limit(200)).scalars().all()
    projs = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    return [
        {
            "id": e.id,
            "voucher_number": e.voucher_number,
            "project_id": e.project_id,
            "project_name": projs.get(e.project_id, ""),
            "site_name": sites.get(e.site_id, "") if e.site_id else "",
            "category": e.category,
            "vendor": e.vendor,
            "description": e.description,
            "amount": float(e.amount),
            "expense_date": e.expense_date.isoformat(),
            "status": e.status,
            "is_estimated": e.is_estimated,
        }
        for e in rows
    ]


@router.post("/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    ctx: AuthContext = Depends(require_permissions("finance:write")),
    db: Session = Depends(get_db),
):
    p = db.get(Project, payload.project_id)
    if not p or p.organization_id != ctx.organization_id:
        raise HTTPException(404, "Project not found")

    exp = Expense(
        organization_id=ctx.organization_id,
        voucher_number=generate_code("EST" if payload.is_estimated else "EXP"),
        project_id=payload.project_id,
        site_id=payload.site_id,
        category=payload.category.upper(),
        vendor=payload.vendor,
        description=payload.description,
        amount=payload.amount,
        expense_date=payload.expense_date,
        status="PENDING",
        is_estimated=payload.is_estimated,
        submitted_by_id=ctx.user.id,
    )
    db.add(exp)
    db.flush()

    if not payload.is_estimated:
        appr = Approval(
            organization_id=ctx.organization_id,
            request_code=generate_code("APR"),
            request_type="EXPENSE_APPROVAL",
            title=f"Expense {exp.voucher_number} — {exp.category}",
            description=exp.description,
            project_id=exp.project_id,
            site_id=exp.site_id,
            requester_id=ctx.user.id,
            financial_impact=exp.amount,
            execution_payload_json={"expense_id": exp.id},
            status="REQUESTED",
        )
        db.add(appr)
        db.flush()
        exp.approval_id = appr.id
        db.add(ApprovalHistory(approval_id=appr.id, from_status=None, to_status="REQUESTED", actor_id=ctx.user.id, notes="Submitted for finance approval."))

    log_audit(db, "EXPENSE_SUBMITTED", "expense", exp.id, {"voucher": exp.voucher_number, "amount": float(exp.amount), "is_estimated": exp.is_estimated}, ctx=ctx)
    db.commit()
    return {"id": exp.id, "voucher_number": exp.voucher_number, "status": exp.status}


@router.post("/expenses/{expense_id}/approve")
def approve_expense(
    expense_id: str,
    ctx: AuthContext = Depends(require_permissions("finance:approve")),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp or exp.organization_id != ctx.organization_id:
        raise HTTPException(404, "Expense not found")
    exp.status = "APPROVED"
    exp.approved_by_id = ctx.user.id
    log_audit(db, "EXPENSE_APPROVED", "expense", exp.id, {"voucher": exp.voucher_number, "amount": float(exp.amount)}, ctx=ctx)
    db.commit()
    return {"id": exp.id, "status": exp.status}


@router.post("/budgets")
def upsert_budget(
    payload: BudgetUpsert,
    ctx: AuthContext = Depends(require_permissions("finance:approve")),
    db: Session = Depends(get_db),
):
    b = db.execute(
        select(Budget).where(
            Budget.project_id == payload.project_id,
            Budget.category == payload.category.upper(),
            Budget.fiscal_period == payload.fiscal_period,
        )
    ).scalar_one_or_none()
    if b:
        b.approved_amount = payload.approved_amount
        b.planned_to_date = payload.planned_to_date
    else:
        b = Budget(
            project_id=payload.project_id,
            category=payload.category.upper(),
            fiscal_period=payload.fiscal_period,
            approved_amount=payload.approved_amount,
            planned_to_date=payload.planned_to_date,
        )
        db.add(b)
    log_audit(db, "BUDGET_UPDATED", "budget", payload.project_id, {"category": payload.category, "amount": float(payload.approved_amount)}, ctx=ctx)
    db.commit()
    return {"status": "saved", "category": b.category, "approved_amount": float(b.approved_amount)}


@router.get("/payments")
def list_payments(
    ctx: AuthContext = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
):
    rows = db.execute(select(Payment).where(Payment.organization_id == ctx.organization_id).order_by(Payment.due_date.desc())).scalars().all()
    projs = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
    return [
        {
            "id": p.id,
            "payment_ref": p.payment_ref,
            "project_name": projs.get(p.project_id, ""),
            "direction": p.direction,
            "counterparty": p.counterparty,
            "amount": float(p.amount),
            "payment_date": p.payment_date.isoformat() if p.payment_date else None,
            "due_date": p.due_date.isoformat() if p.due_date else None,
            "status": p.status,
            "method": p.method,
        }
        for p in rows
    ]


@router.post("/payments", status_code=201)
def create_payment(
    payload: PaymentCreate,
    ctx: AuthContext = Depends(require_permissions("finance:write")),
    db: Session = Depends(get_db),
):
    p = Payment(
        organization_id=ctx.organization_id,
        payment_ref=generate_code("PAY"),
        project_id=payload.project_id,
        direction=payload.direction.upper(),
        counterparty=payload.counterparty,
        amount=payload.amount,
        due_date=payload.due_date,
        status="SCHEDULED",
        method=payload.method,
        notes=payload.notes,
    )
    db.add(p)
    db.commit()
    return {"id": p.id, "payment_ref": p.payment_ref}


@router.get("/funding")
def list_funding(
    ctx: AuthContext = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
):
    projs = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == ctx.organization_id)).scalars().all()}
    rows = db.execute(select(Funding).where(Funding.project_id.in_(list(projs.keys()) or ["__none__"]))).scalars().all()
    return [
        {
            "id": f.id,
            "project_name": projs[f.project_id].name if f.project_id in projs else "",
            "tranche_name": f.tranche_name,
            "source": f.source,
            "committed_amount": float(f.committed_amount),
            "received_amount": float(f.received_amount),
            "expected_date": f.expected_date.isoformat(),
            "received_date": f.received_date.isoformat() if f.received_date else None,
            "status": f.status,
        }
        for f in rows
    ]
