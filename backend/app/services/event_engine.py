from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import AuthContext
from app.core.ws_manager import control_tower_hub
from app.models.operations import OperationalEvent
from app.models.projects import Project, Site
from app.models.resources import Equipment, Inventory, Material
from app.models.workforce import Attendance, Shift, Skill, Worker, WorkerAvailability
from app.services.ai_engine import compute_project_risk_scores
from app.services.audit import emit_notification, generate_code, log_audit
from app.services.finance import compute_portfolio_financials

EVENT_CATALOG: List[Dict[str, Any]] = [
    {
        "event_type": "SUDDEN_ABSENCE",
        "title": "Sudden Absence of Workers",
        "description": "Simulates an unexpected absence spike (e.g., 10 workers unavailable) due to weather, transit disruption, or illness.",
        "default_severity": "CRITICAL",
        "default_params": {"absent_count": 10},
    },
    {
        "event_type": "STEEL_SHORTAGE",
        "title": "Steel Shortage at Active Site",
        "description": "Reduces available steel stock below reorder threshold at a target site to test procurement response.",
        "default_severity": "CRITICAL",
        "default_params": {"reduction_pct": 65},
    },
    {
        "event_type": "MATERIAL_PRICE_INCREASE",
        "title": "Material Price Surge (+15%)",
        "description": "Recomputes projected cost exposure across active projects when vendor prices spike.",
        "default_severity": "HIGH",
        "default_params": {"increase_pct": 15},
    },
    {
        "event_type": "EQUIPMENT_BREAKDOWN",
        "title": "Critical Equipment Breakdown",
        "description": "Marks a primary heavy machine as BREAKDOWN and estimates schedule & rental replacement impact.",
        "default_severity": "HIGH",
        "default_params": {},
    },
    {
        "event_type": "DEADLINE_ADVANCEMENT",
        "title": "Project Deadline Advanced (-7 Days)",
        "description": "Client pulls milestone forward by 7 days; calculates surge labor & overtime exposure.",
        "default_severity": "HIGH",
        "default_params": {"days_earlier": 7},
    },
    {
        "event_type": "BUDGET_REDUCTION",
        "title": "Unexpected Budget Reduction (-10%)",
        "description": "Evaluates project solvency and risk impact after a sudden budget trim.",
        "default_severity": "CRITICAL",
        "default_params": {"cut_pct": 10},
    },
    {
        "event_type": "NEW_URGENT_PROJECT",
        "title": "New Urgent Project Demand",
        "description": "Models resource contention if an emergency municipal contract starts immediately.",
        "default_severity": "HIGH",
        "default_params": {"required_workers": 18, "estimated_budget": 15000000},
    },
    {
        "event_type": "SKILL_SHORTAGE",
        "title": "Specialized Skill Shortage",
        "description": "Simulates scarcity of certified electricians across active sites and highlights backfill options.",
        "default_severity": "HIGH",
        "default_params": {"skill_name": "Electrician", "shortage_count": 4},
    },
    {
        "event_type": "FUNDING_DELAY",
        "title": "Client Funding Tranche Delay",
        "description": "Delays an expected client inflow by 30 days and calculates cashflow coverage risk.",
        "default_severity": "HIGH",
        "default_params": {"delay_days": 30, "delayed_amount": 8500000},
    },
    {
        "event_type": "DEMAND_SPIKE",
        "title": "Sudden Increase in Project Demand",
        "description": "Accelerates task scope requiring surge workforce and material buffer checks.",
        "default_severity": "MEDIUM",
        "default_params": {"demand_increase_pct": 20},
    },
]


def _capture_snapshot(db: Session, org_id: str) -> Dict[str, Any]:
    workers = db.execute(
        select(Worker).where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")
    ).scalars().all()
    risks = compute_project_risk_scores(db, org_id)
    fin = compute_portfolio_financials(db, org_id)
    invs = db.execute(select(Inventory).options(joinedload(Inventory.material))).unique().scalars().all()
    low_stock_count = sum(1 for i in invs if (i.quantity_available - i.quantity_reserved) < i.min_stock_level)
    breakdown_count = len(
        db.execute(select(Equipment).where(Equipment.organization_id == org_id, Equipment.status == "BREAKDOWN")).scalars().all()
    )
    avg_risk = round(sum(r["risk_score"] for r in risks) / max(len(risks), 1), 1)
    return {
        "total_workers": len(workers),
        "available_workers": sum(1 for w in workers if w.availability_status == "AVAILABLE"),
        "assigned_workers": sum(1 for w in workers if w.availability_status == "ASSIGNED"),
        "unavailable_workers": sum(1 for w in workers if w.availability_status not in ("AVAILABLE", "ASSIGNED")),
        "low_stock_alerts": low_stock_count,
        "equipment_breakdowns": breakdown_count,
        "avg_risk_score": avg_risk,
        "high_risk_projects": sum(1 for r in risks if r["risk_level"] in ("HIGH", "CRITICAL")),
        "total_approved_budget": fin["total_approved_budget"],
        "total_remaining_budget": fin["total_remaining_budget"],
        "budget_utilization_pct": fin["budget_utilization_pct"],
    }


def inject_event(
    db: Session,
    ctx: AuthContext,
    event_type: str,
    params: Dict[str, Any],
    project_id: str | None = None,
    site_id: str | None = None,
    custom_title: str | None = None,
) -> Dict[str, Any]:
    """Injects a clearly labeled simulated operational event with full before/after recalculation."""
    org_id = ctx.organization_id
    today = date.today()
    template = next((t for t in EVENT_CATALOG if t["event_type"] == event_type), None)
    if not template:
        raise ValueError(f"Unknown event_type: {event_type}")

    merged_params = {**template["default_params"], **(params or {})}
    before = _capture_snapshot(db, org_id)
    impacted_projects: List[Dict[str, Any]] = []
    recommendations: List[Dict[str, Any]] = []
    description = template["description"]
    affected_summary = ""

    projects = db.execute(select(Project).where(Project.organization_id == org_id)).scalars().all()
    sites = db.execute(select(Site)).scalars().all()
    target_project = db.get(Project, project_id) if project_id else (projects[0] if projects else None)
    target_site = db.get(Site, site_id) if site_id else (
        next((s for s in sites if target_project and s.project_id == target_project.id), sites[0] if sites else None)
    )

    if event_type in ("SUDDEN_ABSENCE", "SKILL_SHORTAGE"):
        count = int(merged_params.get("absent_count" if event_type == "SUDDEN_ABSENCE" else "shortage_count", 10))
        q = select(Worker).where(Worker.organization_id == org_id, Worker.employment_status == "ACTIVE")
        if event_type == "SKILL_SHORTAGE":
            sk_name = str(merged_params.get("skill_name", "Electrician"))
            sk = db.execute(select(Skill).where(Skill.name.ilike(f"%{sk_name}%"))).scalar_one_or_none()
            if sk:
                q = q.where(Worker.primary_skill_id == sk.id)
        if site_id:
            q = q.where(Worker.current_site_id == site_id)
        else:
            q = q.where(Worker.availability_status.in_(("ASSIGNED", "AVAILABLE")))
        candidates = db.execute(q).scalars().all()[:count]

        day_shift = db.execute(select(Shift).where(Shift.organization_id == org_id)).scalars().first()
        proj_hits: Dict[str, int] = {}
        for w in candidates:
            old_proj = w.current_project_id
            w.availability_status = "SICK" if event_type == "SUDDEN_ABSENCE" else "UNAVAILABLE"
            db.add(
                WorkerAvailability(
                    worker_id=w.id,
                    start_date=today,
                    end_date=today + timedelta(days=3),
                    status=w.availability_status,
                    reason=f"[SIMULATED EVENT] {template['title']}",
                )
            )
            if old_proj and w.current_site_id and day_shift:
                existing_att = db.execute(
                    select(Attendance).where(
                        Attendance.worker_id == w.id,
                        Attendance.attendance_date == today,
                        Attendance.shift_id == day_shift.id,
                    )
                ).scalar_one_or_none()
                if not existing_att:
                    db.add(
                        Attendance(
                            worker_id=w.id,
                            project_id=old_proj,
                            site_id=w.current_site_id,
                            shift_id=day_shift.id,
                            attendance_date=today,
                            status="ABSENT",
                            is_simulated=True,
                            notes=f"[SIMULATED] {template['title']}",
                        )
                    )
            if old_proj:
                proj_hits[old_proj] = proj_hits.get(old_proj, 0) + 1

        for pid, hit in proj_hits.items():
            p = db.get(Project, pid)
            if p:
                impacted_projects.append({"project_id": p.id, "project_name": p.name, "workers_impacted": hit, "impact": f"-{hit} active workers"})

        affected_summary = f"{len(candidates)} worker(s) marked temporarily unavailable (simulated)."
        description = f"{affected_summary} Affected active projects recalculated; use Smart Allocation or AI Assistant to formulate recovery."
        recommendations = [
            {"action": "Run Smart Allocation Engine to backfill critical-path sites from available bench", "priority": "HIGH", "link": "/allocation"},
            {"action": "Test a What-If Worker Transfer comparing low-risk vs high-risk sites", "priority": "HIGH", "link": "/simulations"},
            {"action": "Submit approved transfers via the centralized Approval Center", "priority": "MEDIUM", "link": "/approvals"},
        ]

    elif event_type == "STEEL_SHORTAGE":
        reduction_pct = float(merged_params.get("reduction_pct", 65))
        steel = db.execute(select(Material).where(Material.name.ilike("%Steel%"))).scalars().first()
        inv_q = select(Inventory).options(joinedload(Inventory.material))
        if steel:
            inv_q = inv_q.where(Inventory.material_id == steel.id)
        if target_site:
            inv_q = inv_q.where(Inventory.site_id == target_site.id)
        inv = db.execute(inv_q).unique().scalars().first()
        if inv:
            keep_ratio = Decimal(str(max(0.05, 1.0 - reduction_pct / 100.0)))
            old_qty = inv.quantity_available
            new_qty = max(inv.quantity_reserved, (old_qty * keep_ratio).quantize(Decimal("0.01")))
            inv.quantity_available = new_qty
            site_obj = db.get(Site, inv.site_id)
            proj_obj = db.get(Project, site_obj.project_id) if site_obj else None
            if proj_obj:
                impacted_projects.append({"project_id": proj_obj.id, "project_name": proj_obj.name, "impact": f"Steel stock cut {old_qty} → {new_qty} {inv.material.unit}"})
            affected_summary = f"Steel inventory at {site_obj.name if site_obj else 'site'} dropped {old_qty} → {new_qty}."
        recommendations = [
            {"action": "Raise emergency Purchase Order with top-rated steel supplier (approval required)", "priority": "CRITICAL", "link": "/inventory"},
            {"action": "Re-sequence non-structural finishing tasks while awaiting delivery", "priority": "HIGH", "link": "/projects"},
        ]

    elif event_type == "EQUIPMENT_BREAKDOWN":
        eq = db.execute(select(Equipment).where(Equipment.organization_id == org_id, Equipment.status == "IN_USE")).scalars().first()
        if eq:
            eq.status = "BREAKDOWN"
            eq.health_score = max(15, eq.health_score - 55)
            site_obj = db.get(Site, eq.current_site_id) if eq.current_site_id else None
            if site_obj:
                proj_obj = db.get(Project, site_obj.project_id)
                if proj_obj:
                    impacted_projects.append({"project_id": proj_obj.id, "project_name": proj_obj.name, "impact": f"{eq.name} offline"})
            affected_summary = f"{eq.name} ({eq.asset_code}) flagged as BREAKDOWN."
        recommendations = [
            {"action": "Log emergency repair ticket and dispatch backup rented asset", "priority": "CRITICAL", "link": "/equipment"},
            {"action": "Submit rental PO approval for substitute equipment", "priority": "HIGH", "link": "/approvals"},
        ]

    elif event_type in ("MATERIAL_PRICE_INCREASE", "DEADLINE_ADVANCEMENT", "BUDGET_REDUCTION", "NEW_URGENT_PROJECT", "FUNDING_DELAY", "DEMAND_SPIKE"):
        # Non-destructive scenario projection recorded cleanly on the event timeline
        fin_before = compute_portfolio_financials(db, org_id)
        for p in projects[:3]:
            if event_type == "MATERIAL_PRICE_INCREASE":
                inc = float(merged_params.get("increase_pct", 15))
                impact_txt = f"+{inc:.0f}% projected material rate exposure"
            elif event_type == "DEADLINE_ADVANCEMENT":
                d = int(merged_params.get("days_earlier", 7))
                impact_txt = f"Target completion pulled forward by {d} days"
            elif event_type == "BUDGET_REDUCTION":
                c = float(merged_params.get("cut_pct", 10))
                impact_txt = f"-{c:.0f}% budget trim pressure (~₹{float(p.approved_budget) * c / 100:,.0f})"
            elif event_type == "FUNDING_DELAY":
                d = int(merged_params.get("delay_days", 30))
                impact_txt = f"Expected inflow tranche delayed {d} days"
            elif event_type == "NEW_URGENT_PROJECT":
                impact_txt = f"Competes for ~{merged_params.get('required_workers', 18)} active workers"
            else:
                impact_txt = f"+{merged_params.get('demand_increase_pct', 20)}% surge workload"
            impacted_projects.append({"project_id": p.id, "project_name": p.name, "impact": impact_txt})
        affected_summary = f"Advisory projection recorded across {len(impacted_projects)} active project(s). Live budgets/schedules remain unchanged until management approves an action."
        recommendations = [
            {"action": "Open What-If Simulator to quantify exact cost/risk delta before modifying live budgets", "priority": "HIGH", "link": "/simulations"},
            {"action": "Query AI Operations Assistant for tailored recovery steps", "priority": "HIGH", "link": "/intelligence"},
            {"action": "Route approved mitigation plan through Approvals", "priority": "MEDIUM", "link": "/approvals"},
        ]

    db.flush()
    after = _capture_snapshot(db, org_id)

    evt = OperationalEvent(
        organization_id=org_id,
        event_code=generate_code("EVT"),
        event_type=event_type,
        title=custom_title or template["title"],
        description=f"{description} {affected_summary}".strip(),
        severity=template["default_severity"],
        project_id=target_project.id if target_project else None,
        site_id=target_site.id if target_site else None,
        is_simulated=True,
        parameters_json=merged_params,
        before_snapshot_json=before,
        after_snapshot_json=after,
        impacted_projects_json=impacted_projects,
        recommendations_json=recommendations,
        triggered_by_id=ctx.user.id,
        status="ACTIVE",
    )
    db.add(evt)
    log_audit(
        db,
        action="SIMULATED_EVENT_INJECTED",
        entity_type="operational_event",
        entity_id=evt.event_code,
        details={"event_type": event_type, "is_simulated": True, "summary": affected_summary},
        ctx=ctx,
    )
    emit_notification(
        db,
        organization_id=org_id,
        title=f"[SIMULATED] {evt.title}",
        message=affected_summary or evt.description[:180],
        severity="CRITICAL" if evt.severity == "CRITICAL" else "WARNING",
        category="EVENT_INJECTION",
        link_url="/simulations",
        is_simulated=True,
    )
    db.commit()
    db.refresh(evt)

    control_tower_hub.broadcast_sync(
        channel="events",
        event_type=event_type,
        payload={
            "event_id": evt.id,
            "event_code": evt.event_code,
            "title": evt.title,
            "severity": evt.severity,
            "summary": affected_summary,
            "before": before,
            "after": after,
        },
        is_simulated=True,
    )

    return {
        "id": evt.id,
        "event_code": evt.event_code,
        "event_type": evt.event_type,
        "title": evt.title,
        "description": evt.description,
        "severity": evt.severity,
        "is_simulated": evt.is_simulated,
        "before_snapshot": before,
        "after_snapshot": after,
        "impacted_projects": impacted_projects,
        "recommendations": recommendations,
        "status": evt.status,
        "created_at": evt.created_at.isoformat(),
    }
