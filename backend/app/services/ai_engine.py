from datetime import date, timedelta
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

try:
    from sklearn.ensemble import IsolationForest  # type: ignore
    from sklearn.linear_model import Ridge  # type: ignore
    _HAS_SKLEARN = True
except Exception:
    IsolationForest = None  # type: ignore
    Ridge = None  # type: ignore
    _HAS_SKLEARN = False


def _fit_ridge_slope(y: np.ndarray, alpha: float = 2.0) -> float:
    """Fits Ridge regression slope using scikit-learn when available, else exact closed-form NumPy solver."""
    x = np.arange(len(y), dtype=float)
    if _HAS_SKLEARN and Ridge is not None:
        model = Ridge(alpha=alpha)
        model.fit(x.reshape(-1, 1), y)
        return float(model.coef_[0])
    # Exact closed-form centered Ridge: w = cov(x, y) / (var(x) + alpha / n)
    xc = x - x.mean()
    yc = y - y.mean()
    denom = float(np.dot(xc, xc)) + alpha
    return float(np.dot(xc, yc) / denom) if denom > 0 else 0.0

from app.models.finance import Expense
from app.models.projects import Project, Site, Task
from app.models.resources import Equipment, Inventory, Material
from app.models.workforce import Attendance, Skill, Worker, WorkforceRequirement
from app.services.finance import compute_project_financials
from app.services.progress import get_project_schedule_health


def compute_project_risk_scores(db: Session, organization_id: str) -> List[Dict[str, Any]]:
    """5-factor explainable project delay risk model (0-100)."""
    projects = db.execute(
        select(Project).where(Project.organization_id == organization_id)
    ).scalars().all()
    sites_all = db.execute(select(Site)).scalars().all()
    sites_by_proj: Dict[str, List[Site]] = {}
    for s in sites_all:
        sites_by_proj.setdefault(s.project_id, []).append(s)

    inventories = db.execute(
        select(Inventory).options(joinedload(Inventory.material))
    ).unique().scalars().all()
    inv_by_site: Dict[str, List[Inventory]] = {}
    for inv in inventories:
        inv_by_site.setdefault(inv.site_id, []).append(inv)

    reqs = db.execute(
        select(WorkforceRequirement).where(
            WorkforceRequirement.organization_id == organization_id,
            WorkforceRequirement.status.in_(("OPEN", "PARTIALLY_FILLED")),
        )
    ).scalars().all()

    results: List[Dict[str, Any]] = []
    for p in projects:
        sched = get_project_schedule_health(db, p.id)
        fin = compute_project_financials(db, p)
        p_sites = sites_by_proj.get(p.id, [])
        p_site_ids = {s.id for s in p_sites}

        # Factor 1: Schedule variance (0-100, weight 30%)
        sched_gap = max(0.0, -sched["schedule_variance_pct"])
        f_schedule = min(100.0, sched_gap * 2.8)

        # Factor 2: Overdue / critical incomplete tasks (weight 25%)
        total_t = max(sched["total_tasks"], 1)
        delayed_ratio = sched["delayed_tasks_count"] / total_t
        crit_delayed = sum(1 for t in sched["delayed_tasks"] if t["is_critical_path"])
        f_tasks = min(100.0, delayed_ratio * 110.0 + crit_delayed * 18.0)

        # Factor 3: Workforce gap (weight 20%)
        p_reqs = [r for r in reqs if r.project_id == p.id]
        open_slots = sum(max(r.required_count - r.filled_count, 0) for r in p_reqs)
        assigned_count = db.execute(
            select(Worker).where(Worker.current_project_id == p.id, Worker.employment_status == "ACTIVE")
        ).scalars().all()
        target_sum = sum(s.target_workforce for s in p_sites) or 10
        headcount_gap = max(0, target_sum - len(assigned_count))
        f_workforce = min(100.0, open_slots * 11.0 + (headcount_gap / target_sum) * 45.0)

        # Factor 4: Material shortages across project sites (weight 15%)
        low_items = []
        for sid in p_site_ids:
            for inv in inv_by_site.get(sid, []):
                net = float(inv.quantity_available - inv.quantity_reserved)
                min_lvl = float(inv.min_stock_level)
                if net < min_lvl:
                    low_items.append(inv.material.name if inv.material else inv.material_id)
        f_materials = min(100.0, len(low_items) * 28.0)

        # Factor 5: Spending / budget variance (weight 10%)
        util = fin["budget_utilization_pct"]
        comp = float(p.completion_pct)
        burn_gap = max(0.0, util - comp)
        f_spending = min(100.0, burn_gap * 2.5 + (25.0 if util > 90 else 0.0))

        # Status adjustment for completed projects
        if p.status == "COMPLETED":
            score = 5.0
        else:
            score = (
                f_schedule * 0.30
                + f_tasks * 0.25
                + f_workforce * 0.20
                + f_materials * 0.15
                + f_spending * 0.10
            )
            if p.status == "ON_HOLD":
                score = max(score, 62.0)
        score = round(min(100.0, max(0.0, score)), 1)

        if score >= 75:
            level = "CRITICAL"
        elif score >= 55:
            level = "HIGH"
        elif score >= 30:
            level = "MEDIUM"
        else:
            level = "LOW"

        drivers: List[str] = []
        if sched_gap > 5:
            drivers.append(f"Schedule lagging planned curve by {sched_gap:.1f} pp")
        if sched["delayed_tasks_count"] > 0:
            drivers.append(f"{sched['delayed_tasks_count']} overdue task(s) ({crit_delayed} critical path)")
        if open_slots > 0:
            drivers.append(f"{open_slots} unfilled workforce slot(s)")
        if headcount_gap > 0 and open_slots == 0:
            drivers.append(f"Site headcount {headcount_gap} below target ({len(assigned_count)}/{target_sum})")
        if low_items:
            drivers.append(f"Low stock alert: {', '.join(sorted(set(low_items))[:3])}")
        if burn_gap > 8:
            drivers.append(f"Spend burn ({util:.1f}%) outpacing weighted progress ({comp:.1f}%)")
        if not drivers:
            drivers.append("Schedule, workforce, inventory, and spending are within normal bounds")

        results.append(
            {
                "project_id": p.id,
                "project_code": p.code,
                "project_name": p.name,
                "status": p.status,
                "completion_pct": comp,
                "risk_score": score,
                "risk_level": level,
                "factor_breakdown": {
                    "schedule_variance": round(f_schedule, 1),
                    "incomplete_tasks": round(f_tasks, 1),
                    "workforce_shortage": round(f_workforce, 1),
                    "material_availability": round(f_materials, 1),
                    "spending_variance": round(f_spending, 1),
                },
                "weights": {
                    "schedule_variance": 0.30,
                    "incomplete_tasks": 0.25,
                    "workforce_shortage": 0.20,
                    "material_availability": 0.15,
                    "spending_variance": 0.10,
                },
                "open_workforce_slots": open_slots,
                "delayed_tasks_count": sched["delayed_tasks_count"],
                "low_stock_items": sorted(set(low_items)),
                "budget_utilization_pct": util,
                "schedule_variance_pct": sched["schedule_variance_pct"],
                "drivers": drivers,
            }
        )

    results.sort(key=lambda r: r["risk_score"], reverse=True)
    return results


def forecast_workforce_demand(db: Session, organization_id: str, weeks: int = 4) -> Dict[str, Any]:
    """Combines trailing attendance regression (Ridge) with upcoming task skill requirements."""
    today = date.today()
    lookback = today - timedelta(days=30)

    skills = db.execute(select(Skill)).scalars().all()
    skill_by_id = {s.id: s for s in skills}
    skill_by_name = {s.name.lower(): s for s in skills}

    workers = db.execute(
        select(Worker).where(Worker.organization_id == organization_id, Worker.employment_status == "ACTIVE")
    ).scalars().all()

    worker_skill_map = {w.id: w.primary_skill_id for w in workers}
    supply_by_skill: Dict[str, Dict[str, int]] = {}
    for s in skills:
        sw = [w for w in workers if w.primary_skill_id == s.id]
        supply_by_skill[s.id] = {
            "total": len(sw),
            "available": sum(1 for w in sw if w.availability_status == "AVAILABLE"),
            "assigned": sum(1 for w in sw if w.availability_status == "ASSIGNED"),
            "unavailable": sum(1 for w in sw if w.availability_status not in ("AVAILABLE", "ASSIGNED")),
        }

    # Historical daily attendance using pandas
    att_rows = db.execute(
        select(Attendance).where(Attendance.attendance_date >= lookback, Attendance.is_simulated == False)
    ).scalars().all()
    att_data = [
        {
            "date": r.attendance_date,
            "skill_id": worker_skill_map.get(r.worker_id),
            "present": 1.0 if r.status in ("PRESENT", "OVERTIME") else (0.5 if r.status == "HALF_DAY" else 0.0),
        }
        for r in att_rows
        if worker_skill_map.get(r.worker_id)
    ]

    df_att = pd.DataFrame(att_data) if att_data else pd.DataFrame(columns=["date", "skill_id", "present"])

    # Upcoming tasks overlapping each forecast week
    projects = db.execute(
        select(Project).where(Project.organization_id == organization_id, Project.status.in_(("ACTIVE", "APPROVED", "PLANNED")))
    ).scalars().all()
    proj_ids = [p.id for p in projects]
    tasks = db.execute(
        select(Task).where(Task.project_id.in_(proj_ids or ["__none__"]), Task.status != "COMPLETED")
    ).scalars().all()

    # Open workforce requirements
    open_reqs = db.execute(
        select(WorkforceRequirement).where(
            WorkforceRequirement.organization_id == organization_id,
            WorkforceRequirement.status.in_(("OPEN", "PARTIALLY_FILLED")),
        )
    ).scalars().all()

    forecasts_by_skill: List[Dict[str, Any]] = []
    weekly_totals: List[Dict[str, Any]] = []

    week_buckets = [
        (today + timedelta(days=i * 7), today + timedelta(days=(i + 1) * 7 - 1), f"W+{i+1}")
        for i in range(weeks)
    ]

    for w_start, w_end, label in week_buckets:
        weekly_totals.append({"week": label, "start_date": w_start.isoformat(), "end_date": w_end.isoformat(), "demand": 0, "supply": len(workers)})

    for s in skills:
        sup = supply_by_skill[s.id]
        # Fit Ridge regression on trailing daily attendance count for this skill if enough observations
        trend_slope = 0.0
        hist_avg = float(sup["assigned"])
        if not df_att.empty:
            sub = df_att[df_att["skill_id"] == s.id]
            if not sub.empty:
                daily = sub.groupby("date")["present"].sum().reset_index().sort_values("date")
                hist_avg = float(daily["present"].mean())
                if len(daily) >= 5:
                    y = daily["present"].values.astype(float)
                    trend_slope = _fit_ridge_slope(y, alpha=2.0)

        req_open = sum(max(r.required_count - r.filled_count, 0) for r in open_reqs if r.skill_id == s.id)
        weekly_proj: List[Dict[str, Any]] = []
        peak_gap = 0

        for idx, (w_start, w_end, label) in enumerate(week_buckets):
            task_demand = 0
            for t in tasks:
                if t.required_skill and t.required_skill.lower() == s.name.lower():
                    if t.planned_start <= w_end and t.planned_end >= w_start:
                        task_demand += max(t.required_workforce_count, 0)

            trend_component = max(0.0, hist_avg + trend_slope * ((idx + 1) * 7))
            # Blend historical trend & scheduled task demand with open requirements
            forecast_headcount = int(round(max(task_demand, trend_component * 0.9) + (req_open if idx == 0 else req_open * 0.5)))
            gap = forecast_headcount - sup["total"]
            peak_gap = max(peak_gap, gap)
            uncertainty = max(1, int(round(forecast_headcount * 0.12)))
            weekly_proj.append(
                {
                    "week": label,
                    "forecast_demand": forecast_headcount,
                    "low_band": max(0, forecast_headcount - uncertainty),
                    "high_band": forecast_headcount + uncertainty,
                    "total_supply": sup["total"],
                    "gap": gap,
                }
            )
            weekly_totals[idx]["demand"] += forecast_headcount

        forecasts_by_skill.append(
            {
                "skill_id": s.id,
                "skill_name": s.name,
                "category": s.category,
                "total_supply": sup["total"],
                "available_now": sup["available"],
                "assigned_now": sup["assigned"],
                "open_requirements": req_open,
                "historical_daily_avg": round(hist_avg, 1),
                "daily_trend_slope": round(trend_slope, 3),
                "peak_gap": peak_gap,
                "status": "SHORTAGE" if peak_gap > 0 else ("TIGHT" if peak_gap >= -1 else "ADEQUATE"),
                "weekly": weekly_proj,
            }
        )

    forecasts_by_skill.sort(key=lambda x: x["peak_gap"], reverse=True)
    model_label = (
        "Scikit-learn Ridge regression over 30-day attendance + scheduled task skill load + open requirements"
        if _HAS_SKLEARN
        else "Closed-form NumPy Ridge regression over 30-day attendance + scheduled task skill load + open requirements"
    )
    return {
        "model": model_label,
        "horizon_weeks": weeks,
        "generated_for": today.isoformat(),
        "data_points_used": int(len(df_att)),
        "weekly_portfolio_totals": weekly_totals,
        "by_skill": forecasts_by_skill,
    }


def detect_cost_anomalies(db: Session, organization_id: str) -> Dict[str, Any]:
    """Uses Scikit-learn IsolationForest + robust MAD z-score to surface anomalous actual expenses."""
    expenses = db.execute(
        select(Expense).where(
            Expense.organization_id == organization_id,
            Expense.is_estimated == False,
            Expense.status != "REJECTED",
        )
    ).scalars().all()
    projects = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == organization_id)).scalars().all()}

    if not expenses:
        return {"method": "IsolationForest + Category MAD z-score", "anomalies": [], "category_overruns": []}

    rows = [
        {
            "id": e.id,
            "voucher_number": e.voucher_number,
            "project_id": e.project_id,
            "project_name": projects[e.project_id].name if e.project_id in projects else "",
            "category": e.category,
            "vendor": e.vendor or "Unknown",
            "description": e.description,
            "amount": float(e.amount),
            "expense_date": e.expense_date.isoformat(),
            "status": e.status,
        }
        for e in expenses
    ]
    df = pd.DataFrame(rows)

    anomalies: List[Dict[str, Any]] = []
    # Fit per-category IsolationForest & MAD z-score
    for cat, group in df.groupby("category"):
        vals = group["amount"].values
        median = float(np.median(vals))
        mad = float(np.median(np.abs(vals - median))) or float(np.std(vals)) or 1.0

        iso_flags = np.ones(len(vals), dtype=int)
        if _HAS_SKLEARN and IsolationForest is not None and len(vals) >= 6:
            iso = IsolationForest(contamination=0.15, random_state=42)
            iso_flags = iso.fit_predict(vals.reshape(-1, 1))
        elif len(vals) >= 4:
            q1, q3 = np.percentile(vals, [25, 75])
            iqr = float(q3 - q1)
            upper_fence = float(q3 + 1.5 * iqr) if iqr > 0 else float(median * 1.65)
            iso_flags = np.where(vals > upper_fence, -1, 1)

        for idx, (_, row) in enumerate(group.iterrows()):
            z_robust = 0.6745 * (row["amount"] - median) / mad
            is_outlier = (iso_flags[idx] == -1 and row["amount"] > median * 1.45) or (z_robust > 2.6 and row["amount"] > median * 1.6)
            if is_outlier:
                expected = round(median, 2)
                pct_above = round(((row["amount"] - median) / max(median, 1.0)) * 100, 1)
                anomalies.append(
                    {
                        "expense_id": row["id"],
                        "voucher_number": row["voucher_number"],
                        "project_id": row["project_id"],
                        "project_name": row["project_name"],
                        "category": cat,
                        "vendor": row["vendor"],
                        "description": row["description"],
                        "expense_date": row["expense_date"],
                        "actual_amount": row["amount"],
                        "expected_category_baseline": expected,
                        "deviation_pct": pct_above,
                        "robust_z_score": round(float(z_robust), 2),
                        "severity": "CRITICAL" if pct_above >= 120 else "HIGH",
                        "explanation": f"{cat} expense is {pct_above}% above category median (₹{expected:,.0f}).",
                    }
                )

    anomalies.sort(key=lambda a: a["deviation_pct"], reverse=True)

    category_overruns: List[Dict[str, Any]] = []
    for p in projects.values():
        fin = compute_project_financials(db, p)
        for cb in fin["category_breakdown"]:
            if cb["planned_to_date"] > 0 and cb["actual_amount"] > cb["planned_to_date"] * 1.08:
                over_amt = round(cb["actual_amount"] - cb["planned_to_date"], 2)
                over_pct = round((over_amt / cb["planned_to_date"]) * 100, 1)
                category_overruns.append(
                    {
                        "project_id": p.id,
                        "project_name": p.name,
                        "category": cb["category"],
                        "planned_to_date": cb["planned_to_date"],
                        "actual_amount": cb["actual_amount"],
                        "overrun_amount": over_amt,
                        "overrun_pct": over_pct,
                    }
                )
    category_overruns.sort(key=lambda x: x["overrun_pct"], reverse=True)

    anom_method = (
        "Scikit-learn IsolationForest + robust MAD z-score (actual non-estimated expenses only)"
        if _HAS_SKLEARN
        else "NumPy Tukey IQR fence + robust MAD z-score (actual non-estimated expenses only; sklearn binary blocked by OS policy)"
    )
    return {
        "method": anom_method,
        "records_analyzed": len(rows),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies[:12],
        "category_overruns": category_overruns[:12],
    }


def analyze_resource_optimization(db: Session, organization_id: str) -> Dict[str, Any]:
    """Identifies underutilized/available workers, overallocated conflicts, idle equipment, and stock alerts."""
    workers = db.execute(
        select(Worker).options(joinedload(Worker.primary_skill)).where(
            Worker.organization_id == organization_id,
            Worker.employment_status == "ACTIVE",
        )
    ).unique().scalars().all()
    sites = {s.id: s for s in db.execute(select(Site)).scalars().all()}
    projects = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == organization_id)).scalars().all()}

    available_bench = [
        {
            "worker_id": w.id,
            "worker_code": w.worker_code,
            "full_name": w.full_name,
            "skill": w.primary_skill.name if w.primary_skill else "",
            "daily_wage": float(w.daily_wage),
            "location_zone": w.location_zone,
        }
        for w in workers
        if w.availability_status == "AVAILABLE"
    ]

    equipment = db.execute(
        select(Equipment).where(Equipment.organization_id == organization_id)
    ).scalars().all()
    idle_equipment = [
        {
            "equipment_id": eq.id,
            "asset_code": eq.asset_code,
            "name": eq.name,
            "status": eq.status,
            "daily_operating_cost": float(eq.daily_operating_cost),
            "site": sites[eq.current_site_id].name if eq.current_site_id in sites else "Unassigned Depot",
        }
        for eq in equipment
        if eq.status in ("IDLE", "AVAILABLE", "BREAKDOWN")
    ]

    inventories = db.execute(
        select(Inventory).options(joinedload(Inventory.material))
    ).unique().scalars().all()
    shortages = []
    for inv in inventories:
        site = sites.get(inv.site_id)
        if not site or site.project_id not in projects:
            continue
        net = float(inv.quantity_available - inv.quantity_reserved)
        min_l = float(inv.min_stock_level)
        if net < min_l:
            deficit = round(min_l - net, 2)
            unit_cost = float(inv.material.unit_cost) if inv.material else 0.0
            shortages.append(
                {
                    "inventory_id": inv.id,
                    "material_name": inv.material.name if inv.material else "",
                    "unit": inv.material.unit if inv.material else "",
                    "site_id": inv.site_id,
                    "site_name": site.name,
                    "project_name": projects[site.project_id].name,
                    "available_net": net,
                    "min_stock_level": min_l,
                    "deficit": deficit,
                    "estimated_restock_cost": round(deficit * unit_cost * 1.5, 2),
                }
            )
    shortages.sort(key=lambda x: x["deficit"], reverse=True)

    # Site imbalance
    site_balance = []
    for s in sites.values():
        if s.project_id not in projects:
            continue
        assigned = sum(1 for w in workers if w.current_site_id == s.id and w.availability_status == "ASSIGNED")
        variance = assigned - s.target_workforce
        site_balance.append(
            {
                "site_id": s.id,
                "site_name": s.name,
                "project_name": projects[s.project_id].name,
                "assigned": assigned,
                "target": s.target_workforce,
                "variance": variance,
                "status": "UNDERSTAFFED" if variance < -1 else ("SURPLUS" if variance > 2 else "BALANCED"),
            }
        )
    site_balance.sort(key=lambda x: x["variance"])

    return {
        "available_bench_count": len(available_bench),
        "available_bench_sample": available_bench[:15],
        "idle_or_down_equipment_count": len(idle_equipment),
        "idle_or_down_equipment": idle_equipment,
        "material_shortage_count": len(shortages),
        "material_shortages": shortages,
        "site_workforce_balance": site_balance,
    }
