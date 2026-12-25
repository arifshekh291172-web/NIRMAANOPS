from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import AuthContext, get_current_user_context, require_permissions
from app.core.ws_manager import control_tower_hub
from app.models.auth import Organization, Role, User
from app.models.operations import AuditLog, Notification
from app.models.projects import Project, Site
from app.models.resources import Equipment, Inventory
from app.models.workforce import Attendance, Worker
from app.seed.demo_data import seed_database
from app.services.ai_engine import compute_project_risk_scores
from app.services.audit import log_audit
from app.services.finance import compute_portfolio_financials
from app.services.reporting import build_csv_bytes, build_pdf_bytes

router = APIRouter(tags=["Reports, Notifications & Administration"])


def _build_report_dataset(db: Session, ctx: AuthContext, report_type: str, project_id: Optional[str]):
    org_id = ctx.organization_id
    rt = report_type.lower()

    if rt in ("workforce", "wage"):
        workers = db.execute(
            select(Worker).options(joinedload(Worker.primary_skill)).where(Worker.organization_id == org_id).order_by(Worker.worker_code)
        ).unique().scalars().all()
        projs = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}
        sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
        headers = ["Code", "Name", "Skill", "Experience (yrs)", "Daily Wage (INR)", "Status", "Project", "Site"]
        rows = [
            [
                w.worker_code, w.full_name, w.primary_skill.name if w.primary_skill else "",
                float(w.experience_years), float(w.daily_wage), w.availability_status,
                projs.get(w.current_project_id, "-"), sites.get(w.current_site_id, "Bench"),
            ]
            for w in workers
            if not project_id or w.current_project_id == project_id
        ]
        return "Workforce Utilization & Wage Directory", headers, rows

    if rt == "attendance":
        since = date.today() - timedelta(days=30)
        q = select(Attendance).where(Attendance.attendance_date >= since)
        if project_id:
            q = q.where(Attendance.project_id == project_id)
        recs = db.execute(q.order_by(Attendance.attendance_date.desc()).limit(300)).scalars().all()
        workers = {w.id: w for w in db.execute(select(Worker).where(Worker.organization_id == org_id)).scalars().all()}
        sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
        headers = ["Date", "Worker Code", "Worker Name", "Site", "Status", "OT Hours", "Wage Earned (INR)", "Simulated"]
        rows = [
            [
                r.attendance_date.isoformat(),
                workers[r.worker_id].worker_code if r.worker_id in workers else "",
                workers[r.worker_id].full_name if r.worker_id in workers else "",
                sites.get(r.site_id, ""), r.status, float(r.overtime_hours), float(r.wage_earned),
                "Yes" if r.is_simulated else "No",
            ]
            for r in recs
            if r.worker_id in workers
        ]
        return "30-Day Site Attendance Report", headers, rows

    if rt in ("projects", "delays"):
        risks = compute_project_risk_scores(db, org_id)
        if project_id:
            risks = [r for r in risks if r["project_id"] == project_id]
        headers = ["Code", "Project", "Status", "Completion %", "Schedule Var (pp)", "Delayed Tasks", "Open Slots", "Risk Score", "Risk Level"]
        rows = [
            [
                r["project_code"], r["project_name"], r["status"], r["completion_pct"],
                r["schedule_variance_pct"], r["delayed_tasks_count"], r["open_workforce_slots"],
                r["risk_score"], r["risk_level"],
            ]
            for r in risks
        ]
        return "Project Progress & Delay Risk Report", headers, rows

    if rt in ("inventory", "materials"):
        projs = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == org_id)).scalars().all()}
        sites = {s.id: s for s in db.execute(select(Site)).scalars().all()}
        invs = db.execute(select(Inventory).options(joinedload(Inventory.material))).unique().scalars().all()
        headers = ["SKU", "Material", "Site", "Available", "Reserved", "Net", "Min Stock", "Alert", "Stock Value (INR)"]
        rows = []
        for inv in invs:
            s = sites.get(inv.site_id)
            if not s or s.project_id not in projs:
                continue
            if project_id and s.project_id != project_id:
                continue
            net = float(inv.quantity_available - inv.quantity_reserved)
            val = float(inv.quantity_available * (inv.material.unit_cost if inv.material else 0))
            rows.append([
                inv.material.sku if inv.material else "", inv.material.name if inv.material else "",
                s.name, float(inv.quantity_available), float(inv.quantity_reserved), net,
                float(inv.min_stock_level), "LOW STOCK" if net < float(inv.min_stock_level) else "OK", round(val, 2),
            ])
        return "Material Inventory & Shortage Status", headers, rows

    if rt == "equipment":
        eqs = db.execute(select(Equipment).where(Equipment.organization_id == org_id)).scalars().all()
        sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
        headers = ["Asset Code", "Equipment", "Category", "Ownership", "Daily Cost (INR)", "Status", "Health %", "Location"]
        rows = [
            [
                e.asset_code, e.name, e.category, e.ownership_type, float(e.daily_operating_cost),
                e.status, e.health_score, sites.get(e.current_site_id, "Depot"),
            ]
            for e in eqs
        ]
        return "Equipment Fleet & Utilization Report", headers, rows

    if rt in ("finance", "budget", "profitability"):
        if not ctx.has("finance:read"):
            raise HTTPException(403, "Insufficient permissions for financial report.")
        fin = compute_portfolio_financials(db, org_id, project_id=project_id)
        headers = ["Code", "Project", "Contract (INR)", "Approved Budget", "Actual Expenses", "Remaining", "Utilization %", "CPI", "Est. Margin"]
        rows = [
            [
                p["project_code"], p["project_name"], p["contract_value"], p["approved_budget"],
                p["actual_expenses"], p["remaining_budget"], p["budget_utilization_pct"],
                p["cost_performance_index"], p["projected_margin"],
            ]
            for p in fin["projects"]
        ]
        return "Budget vs Actual & Profitability Report", headers, rows

    raise HTTPException(400, f"Unknown report type: {report_type}")


@router.get("/reports/{report_type}")
def preview_report(
    report_type: str,
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("reports:read")),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_dataset(db, ctx, report_type, project_id)
    return {"title": title, "headers": headers, "rows": rows, "row_count": len(rows)}


@router.get("/reports/{report_type}/export")
def export_report(
    report_type: str,
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("reports:read")),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_dataset(db, ctx, report_type, project_id)
    if format == "csv":
        content = build_csv_bytes(headers, rows)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="nirmaanops-{report_type}.csv"'},
        )
    content = build_pdf_bytes(title, f"NIRMAANOPS · {len(rows)} rows", headers, rows)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="nirmaanops-{report_type}.pdf"'},
    )


# ---------- Notifications ----------

@router.get("/notifications")
def list_notifications(
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Notification)
        .where(
            Notification.organization_id == ctx.organization_id,
            (Notification.user_id == ctx.user.id)
            | (Notification.target_role == ctx.role_name)
            | ((Notification.user_id == None) & (Notification.target_role == None)),
        )
        .order_by(Notification.created_at.desc())
        .limit(30)
    ).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "severity": n.severity,
            "category": n.category,
            "is_read": n.is_read,
            "is_simulated": n.is_simulated,
            "link_url": n.link_url,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if n:
        n.is_read = True
        db.commit()
    return {"status": "ok"}


# ---------- Administration ----------

@router.get("/admin/overview")
def admin_overview(
    ctx: AuthContext = Depends(require_permissions("admin:manage")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    org = db.get(Organization, ctx.organization_id)
    users = db.execute(
        select(User).options(joinedload(User.role)).where(User.organization_id == ctx.organization_id).order_by(User.email)
    ).unique().scalars().all()
    roles = db.execute(select(Role).options(joinedload(Role.role_permissions)).order_by(Role.name)).unique().scalars().all()
    audits = db.execute(
        select(AuditLog).where(AuditLog.organization_id == ctx.organization_id).order_by(AuditLog.created_at.desc()).limit(60)
    ).scalars().all()

    return {
        "system": {
            "app_name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
            "database_dialect": settings.db_dialect_label,
            "ws_connections": control_tower_hub.active_connections,
            "external_llm_configured": bool(settings.GEMINI_API_KEY or settings.OPENAI_API_KEY),
            "gemini_configured": bool(settings.GEMINI_API_KEY),
            "gemini_model": settings.GEMINI_MODEL,
            "ai_provider": "google-gemini" if settings.GEMINI_API_KEY else "deterministic-live-db",
        },
        "organization": {
            "id": org.id if org else "",
            "name": org.name if org else "",
            "code": org.code if org else "",
            "currency": org.currency if org else "INR",
            "timezone": org.timezone if org else "Asia/Kolkata",
            "headquarters": org.headquarters if org else "",
            "settings": org.settings_json if org else {},
        },
        "users": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "title": u.title,
                "role": u.role.name,
                "role_display": u.role.display_name,
                "is_active": u.is_active,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
            for u in users
        ],
        "roles": [
            {
                "name": r.name,
                "display_name": r.display_name,
                "description": r.description,
                "permission_count": len(r.role_permissions),
            }
            for r in roles
        ],
        "audit_logs": [
            {
                "id": a.id,
                "actor_email": a.actor_email,
                "actor_role": a.actor_role,
                "action": a.action,
                "entity_type": a.entity_type,
                "details": a.details_json,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
    }


class UserStatusPatch(BaseModel):
    is_active: bool


@router.patch("/admin/users/{user_id}")
def toggle_user_status(
    user_id: str,
    payload: UserStatusPatch,
    ctx: AuthContext = Depends(require_permissions("admin:manage")),
    db: Session = Depends(get_db),
):
    u = db.get(User, user_id)
    if not u or u.organization_id != ctx.organization_id:
        raise HTTPException(404, "User not found")
    if u.id == ctx.user.id and not payload.is_active:
        raise HTTPException(400, "Cannot deactivate your own active admin account.")
    u.is_active = payload.is_active
    log_audit(db, "USER_STATUS_CHANGED", "user", u.id, {"email": u.email, "is_active": u.is_active}, ctx=ctx)
    db.commit()
    return {"id": u.id, "is_active": u.is_active}


@router.post("/admin/reset-demo")
def reset_demo_environment(
    ctx: AuthContext = Depends(require_permissions("admin:manage")),
    db: Session = Depends(get_db),
):
    """One-click demo dataset reset back to clean baseline hackathon state."""
    res = seed_database(db, reset=True)
    return {"status": "reset_complete", **res}
