from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.finance import Budget, Expense, Funding, Payment
from app.models.projects import Project

TWO_DP = Decimal("0.01")
ZERO = Decimal("0.00")


def q2(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def compute_project_financials(db: Session, project: Project) -> Dict[str, Any]:
    """Decimal-exact financial ledger summary strictly separating actual vs estimated costs."""
    budgets = db.execute(select(Budget).where(Budget.project_id == project.id)).scalars().all()
    expenses = db.execute(select(Expense).where(Expense.project_id == project.id)).scalars().all()
    payments = db.execute(select(Payment).where(Payment.project_id == project.id)).scalars().all()
    funding_rows = db.execute(select(Funding).where(Funding.project_id == project.id)).scalars().all()

    approved_budget = q2(project.approved_budget)
    budget_table_total = sum((q2(b.approved_amount) for b in budgets), ZERO)
    effective_budget = approved_budget if approved_budget > ZERO else budget_table_total
    planned_to_date = sum((q2(b.planned_to_date) for b in budgets), ZERO)

    # Strictly separate ACTUAL (APPROVED/PAID, is_estimated=False) from ESTIMATED or PENDING
    actual_expenses = sum(
        (q2(e.amount) for e in expenses if not e.is_estimated and e.status in ("APPROVED", "PAID")),
        ZERO,
    )
    paid_expenses = sum(
        (q2(e.amount) for e in expenses if not e.is_estimated and e.status == "PAID"),
        ZERO,
    )
    pending_expenses = sum(
        (q2(e.amount) for e in expenses if not e.is_estimated and e.status in ("DRAFT", "PENDING")),
        ZERO,
    )
    estimated_commitments = sum(
        (q2(e.amount) for e in expenses if e.is_estimated and e.status != "REJECTED"),
        ZERO,
    )

    budget_utilization_pct = (
        q2((actual_expenses / effective_budget) * Decimal("100"))
        if effective_budget > ZERO
        else ZERO
    )
    remaining_budget = q2(effective_budget - actual_expenses)
    project_variance = q2(actual_expenses - planned_to_date)

    client_inflows = sum(
        (q2(p.amount) for p in payments if p.direction == "CLIENT_INFLOW" and p.status == "PAID"),
        ZERO,
    )
    outstanding_payables = sum(
        (
            q2(p.amount)
            for p in payments
            if p.direction in ("VENDOR_OUTFLOW", "PAYROLL_OUTFLOW") and p.status in ("SCHEDULED", "OVERDUE")
        ),
        ZERO,
    )
    funding_committed = sum((q2(f.committed_amount) for f in funding_rows), ZERO)
    funding_received = sum((q2(f.received_amount) for f in funding_rows), ZERO)

    categories: Dict[str, Dict[str, Decimal]] = {}
    for b in budgets:
        cat = b.category
        categories.setdefault(cat, {"approved": ZERO, "planned": ZERO, "actual": ZERO, "estimated": ZERO})
        categories[cat]["approved"] += q2(b.approved_amount)
        categories[cat]["planned"] += q2(b.planned_to_date)
    for e in expenses:
        if e.status == "REJECTED":
            continue
        cat = e.category
        categories.setdefault(cat, {"approved": ZERO, "planned": ZERO, "actual": ZERO, "estimated": ZERO})
        if e.is_estimated:
            categories[cat]["estimated"] += q2(e.amount)
        elif e.status in ("APPROVED", "PAID"):
            categories[cat]["actual"] += q2(e.amount)

    category_breakdown: List[Dict[str, Any]] = []
    for cat, vals in sorted(categories.items()):
        util = q2((vals["actual"] / vals["approved"]) * Decimal("100")) if vals["approved"] > ZERO else ZERO
        category_breakdown.append(
            {
                "category": cat,
                "approved_amount": float(vals["approved"]),
                "planned_to_date": float(vals["planned"]),
                "actual_amount": float(vals["actual"]),
                "estimated_amount": float(vals["estimated"]),
                "remaining_amount": float(q2(vals["approved"] - vals["actual"])),
                "utilization_pct": float(util),
            }
        )

    completion_pct = Decimal(str(project.completion_pct))
    earned_value = q2((completion_pct / Decimal("100")) * effective_budget)
    cost_performance_index = float(q2(earned_value / actual_expenses)) if actual_expenses > ZERO else 1.0
    projected_margin = q2(project.contract_value - max(actual_expenses, effective_budget))

    return {
        "project_id": project.id,
        "project_code": project.code,
        "project_name": project.name,
        "contract_value": float(q2(project.contract_value)),
        "approved_budget": float(effective_budget),
        "planned_to_date": float(planned_to_date),
        "actual_expenses": float(actual_expenses),
        "paid_expenses": float(paid_expenses),
        "pending_expenses": float(pending_expenses),
        "estimated_commitments": float(estimated_commitments),
        "remaining_budget": float(remaining_budget),
        "budget_utilization_pct": float(budget_utilization_pct),
        "project_variance": float(project_variance),
        "earned_value": float(earned_value),
        "cost_performance_index": cost_performance_index,
        "completion_pct": float(completion_pct),
        "client_inflows": float(client_inflows),
        "outstanding_payables": float(outstanding_payables),
        "funding_committed": float(funding_committed),
        "funding_received": float(funding_received),
        "projected_margin": float(projected_margin),
        "category_breakdown": category_breakdown,
    }


def compute_portfolio_financials(db: Session, organization_id: str, project_id: str | None = None) -> Dict[str, Any]:
    stmt = select(Project).where(Project.organization_id == organization_id)
    if project_id:
        stmt = stmt.where(Project.id == project_id)
    projects = db.execute(stmt).scalars().all()
    summaries = [compute_project_financials(db, p) for p in projects]

    total_budget = sum((q2(s["approved_budget"]) for s in summaries), ZERO)
    total_actual = sum((q2(s["actual_expenses"]) for s in summaries), ZERO)
    total_pending = sum((q2(s["pending_expenses"]) for s in summaries), ZERO)
    total_estimated = sum((q2(s["estimated_commitments"]) for s in summaries), ZERO)
    total_planned = sum((q2(s["planned_to_date"]) for s in summaries), ZERO)
    total_contract = sum((q2(s["contract_value"]) for s in summaries), ZERO)
    total_inflows = sum((q2(s["client_inflows"]) for s in summaries), ZERO)
    total_payables = sum((q2(s["outstanding_payables"]) for s in summaries), ZERO)
    total_funding_committed = sum((q2(s["funding_committed"]) for s in summaries), ZERO)
    total_funding_received = sum((q2(s["funding_received"]) for s in summaries), ZERO)

    util = q2((total_actual / total_budget) * Decimal("100")) if total_budget > ZERO else ZERO
    return {
        "total_contract_value": float(total_contract),
        "total_approved_budget": float(total_budget),
        "total_planned_to_date": float(total_planned),
        "total_actual_expenses": float(total_actual),
        "total_pending_expenses": float(total_pending),
        "total_estimated_commitments": float(total_estimated),
        "total_remaining_budget": float(q2(total_budget - total_actual)),
        "budget_utilization_pct": float(util),
        "total_variance": float(q2(total_actual - total_planned)),
        "total_client_inflows": float(total_inflows),
        "total_outstanding_payables": float(total_payables),
        "total_funding_committed": float(total_funding_committed),
        "total_funding_received": float(total_funding_received),
        "projects": summaries,
    }
