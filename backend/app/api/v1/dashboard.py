from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.core.ws_manager import control_tower_hub
from app.models.finance import Expense
from app.models.operations import Approval, AuditLog, OperationalEvent
from app.models.projects import Project, Site
from app.models.resources import Equipment, Inventory, Material
from app.models.workforce import Attendance, Worker, WorkforceRequirement
from app.services.ai_engine import compute_project_risk_scores
from app.services.finance import compute_portfolio_financials

router = APIRouter(tags=["Command Center"])


@router.get("/dashboard/overview")
def get_dashboard_overview(
    project_id: Optional[str] = Query(None),
    site_id: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    ctx: AuthContext = Depends(require_permissions("dashboard:read")),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    today = date.today()
    d_from = date_from or (today - timedelta(days=180))
    d_to = date_to or today

    proj_q = select(Project).where(Project.organization_id == org_id)
    if project_id:
        proj_q = proj_q.where(Project.id == project_id)
    projects = db.execute(proj_q).scalars().all()
    proj_ids = {p.id for p in projects}

    sites_q = select(Site).where(Site.project_id.in_(proj_ids or {"__none__"}))
    if site_id:
        sites_q = sites_q.where(Site.id == site_id)
    sites = db.execute(sites_q).scalars().all()
    site_ids = {s.id for s in sites}

    worker_q = select(Worker).options(joinedload(Worker.primary_skill)).where(
        Worker.organization_id == org_id, Worker.employment_status == "ACTIVE"
    )
    if project_id:
        worker_q = worker_q.where(Worker.current_project_id == project_id)
    if site_id:
        worker_q = worker_q.where(Worker.current_site_id == site_id)
    workers = db.execute(worker_q).unique().scalars().all()

    total_org_workers = len(
        db.execute(select(Worker).where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")).scalars().all()
    )
    available_org_workers = len(
        db.execute(
            select(Worker).where(
                Worker.organization_id == org_id,
                Worker.employment_status == "ACTIVE",
                Worker.availability_status == "AVAILABLE",
            )
        ).scalars().all()
    )
    assigned_org_workers = len(
        db.execute(
            select(Worker).where(
                Worker.organization_id == org_id,
                Worker.employment_status == "ACTIVE",
                Worker.availability_status == "ASSIGNED",
            )
        ).scalars().all()
    )

    # Latest attendance snapshot (today if marked, otherwise most recent date with records)
    att_today_q = select(Attendance).where(Attendance.attendance_date == today)
    if site_ids and (project_id or site_id):
        att_today_q = att_today_q.where(Attendance.site_id.in_(site_ids))
    att_today = db.execute(att_today_q).scalars().all()
    att_ref_date = today
    if not att_today:
        latest = db.execute(select(Attendance.attendance_date).order_by(Attendance.attendance_date.desc()).limit(1)).scalar_one_or_none()
        if latest:
            att_ref_date = latest
            q_lat = select(Attendance).where(Attendance.attendance_date == latest)
            if site_ids and (project_id or site_id):
                q_lat = q_lat.where(Attendance.site_id.in_(site_ids))
            att_today = db.execute(q_lat).scalars().all()

    present_count = sum(1 for a in att_today if a.status in ("PRESENT", "OVERTIME"))
    half_count = sum(1 for a in att_today if a.status == "HALF_DAY")
    att_pct = round(((present_count + half_count * 0.5) / max(len(att_today), 1)) * 100, 1) if att_today else 0.0

    # Financials (redacted if caller lacks finance:read)
    can_fin = ctx.has("finance:read")
    fin = compute_portfolio_financials(db, org_id, project_id=project_id) if can_fin else None

    # Monthly spending trend from actual expenses
    monthly_spend = []
    if can_fin:
        exp_q = select(Expense).where(
            Expense.organization_id == org_id,
            Expense.is_estimated == False,
            Expense.status.in_(("APPROVED", "PAID")),
            Expense.expense_date >= d_from,
            Expense.expense_date <= d_to,
        )
        if project_id:
            exp_q = exp_q.where(Expense.project_id == project_id)
        if site_id:
            exp_q = exp_q.where(Expense.site_id == site_id)
        exps = db.execute(exp_q).scalars().all()
        by_month: dict[str, dict[str, float]] = defaultdict(lambda: {"actual": 0.0, "labor": 0.0, "material": 0.0, "other": 0.0})
        for e in exps:
            mkey = e.expense_date.strftime("%Y-%m")
            amt = float(e.amount)
            by_month[mkey]["actual"] += amt
            if e.category == "LABOR":
                by_month[mkey]["labor"] += amt
            elif e.category == "MATERIAL":
                by_month[mkey]["material"] += amt
            else:
                by_month[mkey]["other"] += amt
        monthly_spend = [{"month": k, **{mk: round(mv, 2) for mk, mv in v.items()}} for k, v in sorted(by_month.items())]

    # Risks & delayed projects
    risks = compute_project_risk_scores(db, org_id)
    if project_id:
        risks = [r for r in risks if r["project_id"] == project_id]
    delayed_projects = sum(1 for r in risks if r["delayed_tasks_count"] > 0 or r["risk_level"] in ("HIGH", "CRITICAL"))
    risk_dist = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for r in risks:
        risk_dist[r["risk_level"]] = risk_dist.get(r["risk_level"], 0) + 1

    # Low stock alerts
    inv_q = select(Inventory).options(joinedload(Inventory.material))
    if site_ids and (project_id or site_id):
        inv_q = inv_q.where(Inventory.site_id.in_(site_ids))
    invs = db.execute(inv_q).unique().scalars().all()
    shortage_alerts = []
    for inv in invs:
        net = float(inv.quantity_available - inv.quantity_reserved)
        if net < float(inv.min_stock_level):
            s_obj = db.get(Site, inv.site_id)
            shortage_alerts.append(
                {
                    "inventory_id": inv.id,
                    "material_name": inv.material.name if inv.material else "",
                    "unit": inv.material.unit if inv.material else "",
                    "site_name": s_obj.name if s_obj else "",
                    "net_available": net,
                    "min_stock_level": float(inv.min_stock_level),
                }
            )

    # Pending approvals
    pending_approvals = db.execute(
        select(Approval).where(
            Approval.organization_id == org_id,
            Approval.status.in_(("REQUESTED", "UNDER_REVIEW")),
        )
    ).scalars().all()

    # Site performance chart
    site_perf = []
    all_org_workers = db.execute(
        select(Worker).where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")
    ).scalars().all()
    for s in sites:
        sc = sum(1 for w in all_org_workers if w.current_site_id == s.id and w.availability_status == "ASSIGNED")
        site_perf.append(
            {
                "site_id": s.id,
                "site_code": s.code,
                "site_name": s.name,
                "assigned": sc,
                "target": s.target_workforce,
                "utilization_pct": round((sc / max(s.target_workforce, 1)) * 100, 1),
                "safety_issues": s.safety_issues_count,
                "status": s.status,
            }
        )

    # Skill utilization distribution
    by_skill: dict[str, dict[str, int]] = defaultdict(lambda: {"assigned": 0, "available": 0, "unavailable": 0})
    for w in all_org_workers:
        sk = w.primary_skill.name if w.primary_skill else "Other"
        if w.availability_status == "ASSIGNED":
            by_skill[sk]["assigned"] += 1
        elif w.availability_status == "AVAILABLE":
            by_skill[sk]["available"] += 1
        else:
            by_skill[sk]["unavailable"] += 1
    workforce_utilization = [{"skill": k, **v} for k, v in sorted(by_skill.items())]

    # Resource consumption (inventory value by category)
    cons_by_cat: dict[str, float] = defaultdict(float)
    for inv in invs:
        if inv.material:
            cons_by_cat[inv.material.category] += float(inv.quantity_available * inv.material.unit_cost)
    resource_distribution = [{"category": k, "stock_value": round(v, 2)} for k, v in sorted(cons_by_cat.items())]

    # Operational activity timeline
    audits = db.execute(
        select(AuditLog).where(AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()).limit(12)
    ).scalars().all()
    timeline = [
        {
            "id": a.id,
            "action": a.action,
            "entity_type": a.entity_type,
            "actor_email": a.actor_email,
            "actor_role": a.actor_role,
            "details": a.details_json,
            "created_at": a.created_at.isoformat(),
        }
        for a in audits
    ]

    overall_completion = (
        round(sum(float(p.completion_pct) for p in projects) / len(projects), 1) if projects else 0.0
    )

    project_comparison = [
        {
            "project_id": p.id,
            "code": p.code,
            "name": p.name,
            "status": p.status,
            "completion_pct": float(p.completion_pct),
            "budget_utilization_pct": next(
                (fp["budget_utilization_pct"] for fp in (fin["projects"] if fin else []) if fp["project_id"] == p.id),
                None,
            ),
            "approved_budget": float(p.approved_budget) if can_fin else None,
            "actual_expenses": next(
                (fp["actual_expenses"] for fp in (fin["projects"] if fin else []) if fp["project_id"] == p.id),
                None,
            ),
            "risk_score": next((r["risk_score"] for r in risks if r["project_id"] == p.id), 0),
            "risk_level": next((r["risk_level"] for r in risks if r["project_id"] == p.id), "LOW"),
        }
        for p in projects
    ]

    return {
        "kpis": {
            "active_projects": sum(1 for p in projects if p.status == "ACTIVE"),
            "total_projects": len(projects),
            "total_sites": len(sites),
            "total_workforce": total_org_workers if not (project_id or site_id) else len(workers),
            "available_workers": available_org_workers,
            "assigned_workers": assigned_org_workers,
            "attendance_reference_date": att_ref_date.isoformat(),
            "attendance_present": present_count,
            "attendance_total_marked": len(att_today),
            "attendance_pct": att_pct,
            "total_budget": fin["total_approved_budget"] if fin else None,
            "total_expenses": fin["total_actual_expenses"] if fin else None,
            "remaining_budget": fin["total_remaining_budget"] if fin else None,
            "budget_utilization_pct": fin["budget_utilization_pct"] if fin else None,
            "overall_completion_pct": overall_completion,
            "delayed_projects": delayed_projects,
            "material_shortage_alerts": len(shortage_alerts),
            "pending_approvals": len(pending_approvals),
        },
        "finance_visible": can_fin,
        "project_comparison": project_comparison,
        "monthly_spend_trends": monthly_spend,
        "workforce_utilization": workforce_utilization,
        "site_performance": site_perf,
        "resource_distribution": resource_distribution,
        "risk_distribution": [{"level": k, "count": v} for k, v in risk_dist.items()],
        "shortage_alerts": shortage_alerts[:6],
        "activity_timeline": timeline,
    }


@router.get("/control-tower/live")
def get_control_tower_snapshot(
    ctx: AuthContext = Depends(require_permissions("dashboard:read")),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization_id
    sites = db.execute(select(Site).options(joinedload(Site.project))).unique().scalars().all()
    workers = db.execute(select(Worker).where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")).scalars().all()
    events = db.execute(
        select(OperationalEvent).where(OperationalEvent.organization_id == org_id).order_by(OperationalEvent.created_at.desc()).limit(15)
    ).scalars().all()
    approvals = db.execute(
        select(Approval).where(Approval.organization_id == org_id, Approval.status.in_(("REQUESTED", "UNDER_REVIEW"))).order_by(Approval.created_at.desc()).limit(10)
    ).scalars().all()
    eq_down = db.execute(
        select(Equipment).where(Equipment.organization_id == org_id, Equipment.status.in_(("BREAKDOWN", "MAINTENANCE")))
    ).scalars().all()
    open_reqs = db.execute(
        select(WorkforceRequirement).where(
            WorkforceRequirement.organization_id == org_id,
            WorkforceRequirement.status.in_(("OPEN", "PARTIALLY_FILLED")),
        )
    ).scalars().all()

    site_cards = []
    for s in sites:
        if s.project and s.project.organization_id != org_id:
            continue
        sw = [w for w in workers if w.current_site_id == s.id and w.availability_status == "ASSIGNED"]
        site_cards.append(
            {
                "site_id": s.id,
                "code": s.code,
                "name": s.name,
                "project_name": s.project.name if s.project else "",
                "location": s.location,
                "status": s.status,
                "active_workers": len(sw),
                "target_workforce": s.target_workforce,
                "safety_issues_count": s.safety_issues_count,
                "open_requirements": sum(max(r.required_count - r.filled_count, 0) for r in open_reqs if r.site_id == s.id),
            }
        )

    return {
        "ws_connections": control_tower_hub.active_connections,
        "sites": site_cards,
        "recent_events": [
            {
                "id": e.id,
                "event_code": e.event_code,
                "event_type": e.event_type,
                "title": e.title,
                "description": e.description,
                "severity": e.severity,
                "is_simulated": e.is_simulated,
                "status": e.status,
                "impacted_projects": e.impacted_projects_json,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
        "pending_approvals": [
            {
                "id": a.id,
                "request_code": a.request_code,
                "request_type": a.request_type,
                "title": a.title,
                "financial_impact": float(a.financial_impact),
                "status": a.status,
            }
            for a in approvals
        ],
        "equipment_alerts": [
            {"id": eq.id, "asset_code": eq.asset_code, "name": eq.name, "status": eq.status, "health_score": eq.health_score}
            for eq in eq_down
        ],
    }


@router.get("/search")
def global_search(
    q: str = Query(min_length=1, max_length=100),
    ctx: AuthContext = Depends(require_permissions("dashboard:read")),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    org_id = ctx.organization_id
    projs = db.execute(select(Project).where(Project.organization_id == org_id, (Project.name.ilike(term) | Project.code.ilike(term))).limit(5)).scalars().all()
    sites = db.execute(select(Site).where(Site.name.ilike(term) | Site.code.ilike(term)).limit(5)).scalars().all()
    workers = db.execute(select(Worker).where(Worker.organization_id == org_id, (Worker.full_name.ilike(term) | Worker.worker_code.ilike(term))).limit(5)).scalars().all()
    mats = db.execute(select(Material).where(Material.organization_id == org_id, (Material.name.ilike(term) | Material.sku.ilike(term))).limit(5)).scalars().all()
    return {
        "projects": [{"id": p.id, "label": f"{p.code} · {p.name}", "href": f"/projects/{p.id}"} for p in projs],
        "sites": [{"id": s.id, "label": f"{s.code} · {s.name}", "href": "/sites"} for s in sites],
        "workers": [{"id": w.id, "label": f"{w.worker_code} · {w.full_name}", "href": "/workforce"} for w in workers],
        "materials": [{"id": m.id, "label": f"{m.sku} · {m.name}", "href": "/inventory"} for m in mats],
    }
