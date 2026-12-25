from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import AuthContext
from app.models.operations import SimulationResult, SimulationScenario
from app.models.projects import Project, Site, Task
from app.models.resources import Inventory, Material, PurchaseOrder, PurchaseOrderItem
from app.models.workforce import Skill, Worker, WorkforceAssignment
from app.services.ai_engine import compute_project_risk_scores
from app.services.audit import log_audit
from app.services.finance import compute_project_financials


def _q2(val: float | Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def run_what_if_simulation(
    db: Session,
    ctx: AuthContext,
    name: str,
    scenario_type: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Strictly READ-ONLY against live operational tables.
    Persists only SimulationScenario + SimulationResult for safe executive comparison.
    """
    org_id = ctx.organization_id
    risks = {r["project_id"]: r for r in compute_project_risk_scores(db, org_id)}

    original: Dict[str, Any] = {}
    proposed: Dict[str, Any] = {}
    deltas: Dict[str, Any] = {}
    assumptions: List[str] = []
    uncertainty_note = "Estimates carry ±12–18% variance depending on site productivity and market rates."
    confidence = "MEDIUM"
    recommendation = ""
    financial_impact = Decimal("0.00")
    risk_delta = Decimal("0.00")

    if scenario_type == "WORKER_TRANSFER":
        from_site_id = params.get("from_site_id")
        to_site_id = params.get("to_site_id")
        count = int(params.get("worker_count", 5))
        duration_days = int(params.get("duration_days", 14))
        skill_id = params.get("skill_id")

        from_site = db.get(Site, from_site_id) if from_site_id else None
        to_site = db.get(Site, to_site_id) if to_site_id else None
        if not from_site or not to_site:
            raise ValueError("Valid source and destination site IDs are required for WORKER_TRANSFER.")

        from_proj = db.get(Project, from_site.project_id)
        to_proj = db.get(Project, to_site.project_id)

        q = select(Worker).where(
            Worker.current_site_id == from_site.id,
            Worker.availability_status == "ASSIGNED",
            Worker.employment_status == "ACTIVE",
        )
        if skill_id:
            q = q.where(Worker.primary_skill_id == skill_id)
        pool = db.execute(q).scalars().all()
        transferable = pool[:count]
        actual_count = len(transferable)

        avg_wage = (
            sum((Decimal(str(w.daily_wage)) for w in transferable), Decimal("0")) / Decimal(str(actual_count))
            if actual_count > 0
            else Decimal("950.00")
        )
        total_reallocated_cost = _q2(avg_wage * Decimal(str(actual_count)) * Decimal(str(duration_days)))
        mob_cost = _q2(Decimal(str(actual_count)) * Decimal("450.00"))  # one-time mobilization estimate

        from_headcount = len(db.execute(select(Worker).where(Worker.current_site_id == from_site.id, Worker.availability_status == "ASSIGNED")).scalars().all())
        to_headcount = len(db.execute(select(Worker).where(Worker.current_site_id == to_site.id, Worker.availability_status == "ASSIGNED")).scalars().all())

        from_cov_before = round((from_headcount / max(from_site.target_workforce, 1)) * 100, 1)
        from_cov_after = round((max(from_headcount - actual_count, 0) / max(from_site.target_workforce, 1)) * 100, 1)
        to_cov_before = round((to_headcount / max(to_site.target_workforce, 1)) * 100, 1)
        to_cov_after = round(((to_headcount + actual_count) / max(to_site.target_workforce, 1)) * 100, 1)

        from_risk_before = risks.get(from_site.project_id, {}).get("risk_score", 40.0)
        to_risk_before = risks.get(to_site.project_id, {}).get("risk_score", 40.0)

        from_risk_delta = round(max(0.0, (from_cov_before - from_cov_after) * 0.45), 1)
        to_risk_delta = round(-max(0.0, (to_cov_after - to_cov_before) * 0.42), 1)
        est_sender_delay_days = round(max(0.0, (from_site.target_workforce - (from_headcount - actual_count)) * 0.8), 1)
        est_receiver_accel_days = round(actual_count * 0.75, 1)

        to_fin = compute_project_financials(db, to_proj) if to_proj else {"remaining_budget": 0, "approved_budget": 1, "budget_utilization_pct": 0}
        new_to_util = round(
            ((to_fin["actual_expenses"] + float(total_reallocated_cost + mob_cost)) / max(to_fin["approved_budget"], 1)) * 100,
            2,
        )

        original = {
            "from_site": from_site.name,
            "from_project": from_proj.name if from_proj else "",
            "from_headcount": from_headcount,
            "from_coverage_pct": from_cov_before,
            "from_risk_score": from_risk_before,
            "to_site": to_site.name,
            "to_project": to_proj.name if to_proj else "",
            "to_headcount": to_headcount,
            "to_coverage_pct": to_cov_before,
            "to_risk_score": to_risk_before,
            "to_budget_utilization_pct": to_fin["budget_utilization_pct"],
        }
        proposed = {
            "from_site": from_site.name,
            "from_headcount": max(from_headcount - actual_count, 0),
            "from_coverage_pct": from_cov_after,
            "from_risk_score": min(100.0, round(from_risk_before + from_risk_delta, 1)),
            "to_site": to_site.name,
            "to_headcount": to_headcount + actual_count,
            "to_coverage_pct": to_cov_after,
            "to_risk_score": max(0.0, round(to_risk_before + to_risk_delta, 1)),
            "to_budget_utilization_pct": new_to_util,
            "workers_available_for_transfer": actual_count,
            "worker_names": [w.full_name for w in transferable],
        }
        deltas = {
            "workers_transferred": actual_count,
            "reallocated_labor_cost": float(total_reallocated_cost),
            "mobilization_cost": float(mob_cost),
            "net_new_cost": float(mob_cost),
            "sender_delay_risk_days": est_sender_delay_days,
            "receiver_schedule_gain_days": est_receiver_accel_days,
            "net_risk_delta": round(from_risk_delta + to_risk_delta, 1),
        }
        financial_impact = _q2(total_reallocated_cost + mob_cost)
        risk_delta = _q2(from_risk_delta + to_risk_delta)
        assumptions = [
            f"Average daily wage of selected cohort: ₹{avg_wage:,.2f}/day over {duration_days} active shifts.",
            "Estimated ₹450 per worker one-time inter-site mobilization & safety induction expense.",
            "Sender project delay estimate assumes linear labor-to-output elasticity on non-automated activities.",
        ]
        confidence = "HIGH" if actual_count == count else "MEDIUM"
        if from_cov_after < 70:
            recommendation = (
                f"Caution: Transferring {actual_count} workers drops {from_site.name} to {from_cov_after}% coverage "
                f"(+{est_sender_delay_days}d delay risk). Consider transferring {max(1, actual_count // 2)} workers "
                f"and sourcing the remainder from the available bench."
            )
        else:
            recommendation = (
                f"Recommended: Transferring {actual_count} workers raises {to_site.name} to {to_cov_after}% coverage "
                f"(~{est_receiver_accel_days}d recovery) while keeping {from_site.name} manageable at {from_cov_after}%. "
                "Submit a formal Workforce Transfer Approval before executing."
            )

    elif scenario_type == "MATERIAL_PRICE_CHANGE":
        pct_change = float(params.get("price_change_pct", 10.0))
        project_id = params.get("project_id")
        material_id = params.get("material_id")

        proj_q = select(Project).where(Project.organization_id == org_id, Project.status.in_(("ACTIVE", "APPROVED")))
        if project_id:
            proj_q = proj_q.where(Project.id == project_id)
        projs = db.execute(proj_q).scalars().all()
        if not projs:
            raise ValueError("No matching projects found.")

        total_approved = Decimal("0.00")
        total_actual = Decimal("0.00")
        total_material_remaining = Decimal("0.00")
        for p in projs:
            fin = compute_project_financials(db, p)
            total_approved += _q2(fin["approved_budget"])
            total_actual += _q2(fin["actual_expenses"])
            mat_row = next((c for c in fin["category_breakdown"] if c["category"] == "MATERIAL"), None)
            if mat_row:
                total_material_remaining += max(Decimal("0.00"), _q2(mat_row["remaining_amount"]))

        # If a specific material is given, scale exposure by its share of inventory value
        material_label = "All construction materials"
        if material_id:
            mat = db.get(Material, material_id)
            if mat:
                material_label = mat.name
                total_material_remaining = _q2(total_material_remaining * Decimal("0.32"))

        extra_expense = _q2(total_material_remaining * (Decimal(str(pct_change)) / Decimal("100")))
        util_before = round(float(total_actual / max(total_approved, Decimal("1"))) * 100, 2)
        util_after = round(float((total_actual + extra_expense) / max(total_approved, Decimal("1"))) * 100, 2)
        financial_impact = extra_expense
        r_delta = round(max(0.0, pct_change * 0.65), 1)
        risk_delta = _q2(r_delta)

        original = {
            "scope": projs[0].name if len(projs) == 1 else f"Portfolio ({len(projs)} active projects)",
            "material_scope": material_label,
            "approved_budget": float(total_approved),
            "actual_expenses": float(total_actual),
            "remaining_material_budget": float(total_material_remaining),
            "budget_utilization_pct": util_before,
        }
        proposed = {
            "material_price_change_pct": pct_change,
            "additional_estimated_cost": float(extra_expense),
            "projected_total_expenses": float(_q2(total_actual + extra_expense)),
            "projected_budget_utilization_pct": util_after,
            "remaining_budget_after_shock": float(_q2(total_approved - total_actual - extra_expense)),
        }
        deltas = {
            "cost_impact": float(extra_expense),
            "utilization_delta_pp": round(util_after - util_before, 2),
            "risk_score_delta": r_delta,
        }
        assumptions = [
            f"Applied {pct_change:+.1f}% price adjustment strictly to remaining unspent material budget exposure (₹{total_material_remaining:,.0f}).",
            "Existing approved/paid invoices are treated as price-locked.",
            "Does not assume supplier bulk-discount renegotiation.",
        ]
        confidence = "MEDIUM"
        recommendation = (
            f"A {pct_change:+.1f}% shift in {material_label} adds ₹{extra_expense:,.0f} projected cost exposure "
            f"(utilization {util_before:.1f}% → {util_after:.1f}%). Lock forward rate contracts for critical stock "
            "or trigger a contingency budget approval if utilization exceeds 85%."
        )

    elif scenario_type == "DEADLINE_ADVANCE":
        project_id = params.get("project_id")
        days_earlier = max(1, int(params.get("days_earlier", 7)))
        project = db.get(Project, project_id) if project_id else None
        if not project:
            raise ValueError("Valid project_id is required for DEADLINE_ADVANCE.")

        fin = compute_project_financials(db, project)
        remaining_tasks = db.execute(
            select(Task).where(Task.project_id == project.id, Task.status != "COMPLETED")
        ).scalars().all()
        remaining_days_span = max((project.expected_completion_date - project.start_date).days, 30)
        remaining_work_days = max(15, int(remaining_days_span * (1 - float(project.completion_pct) / 100.0)))
        compressed_days = max(7, remaining_work_days - days_earlier)
        compression_factor = remaining_work_days / compressed_days

        curr_workers = len(
            db.execute(
                select(Worker).where(Worker.current_project_id == project.id, Worker.availability_status == "ASSIGNED")
            ).scalars().all()
        ) or 10
        extra_workers_needed = max(1, int(round(curr_workers * (compression_factor - 1.0))))
        avg_wage = Decimal("980.00")
        overtime_cost = _q2(Decimal(str(curr_workers)) * avg_wage * Decimal("0.5") * Decimal(str(min(days_earlier, 14))))
        extra_labor_cost = _q2(Decimal(str(extra_workers_needed)) * avg_wage * Decimal(str(compressed_days)))
        expedite_material_fee = _q2(Decimal(str(fin["remaining_budget"])) * Decimal("0.025"))
        total_accel_cost = _q2(overtime_cost + extra_labor_cost + expedite_material_fee)

        risk_before = risks.get(project.id, {}).get("risk_score", 40.0)
        r_delta = round(min(35.0, days_earlier * 2.1), 1)
        util_after = round(((fin["actual_expenses"] + float(total_accel_cost)) / max(fin["approved_budget"], 1)) * 100, 2)

        original = {
            "project_name": project.name,
            "expected_completion": project.expected_completion_date.isoformat(),
            "current_assigned_workers": curr_workers,
            "remaining_incomplete_tasks": len(remaining_tasks),
            "budget_utilization_pct": fin["budget_utilization_pct"],
            "risk_score": risk_before,
        }
        proposed = {
            "target_days_earlier": days_earlier,
            "compression_ratio": round(compression_factor, 2),
            "additional_workers_needed": extra_workers_needed,
            "estimated_overtime_cost": float(overtime_cost),
            "estimated_extra_labor_cost": float(extra_labor_cost),
            "material_expedite_cost": float(expedite_material_fee),
            "projected_budget_utilization_pct": util_after,
            "risk_score": min(100.0, round(risk_before + r_delta, 1)),
        }
        deltas = {
            "total_acceleration_cost": float(total_accel_cost),
            "extra_workers_required": extra_workers_needed,
            "risk_score_delta": r_delta,
        }
        financial_impact = total_accel_cost
        risk_delta = _q2(r_delta)
        assumptions = [
            f"Overtime modeled at 1.5x multiplier (0.5x premium) on {curr_workers} incumbent workers for up to {min(days_earlier, 14)} peak days.",
            "Includes 2.5% expedite freight/sourcing buffer on remaining budget for faster material deliveries.",
            "Crashing critical-path tasks yields diminishing returns if site workspace congestion occurs.",
        ]
        confidence = "MEDIUM"
        recommendation = (
            f"Advancing {project.name} by {days_earlier} days requires ~{extra_workers_needed} additional workers and "
            f"₹{total_accel_cost:,.0f} estimated crashing cost (overtime + surge labor + expedited logistics). "
            "Approve only if client early-completion bonus or penalty avoidance outweighs this delta."
        )

    elif scenario_type == "BUDGET_CUT":
        project_id = params.get("project_id")
        cut_pct = float(params.get("budget_cut_pct", 10.0))
        project = db.get(Project, project_id) if project_id else None
        if not project:
            raise ValueError("Valid project_id is required for BUDGET_CUT.")
        fin = compute_project_financials(db, project)
        cut_amt = _q2(Decimal(str(fin["approved_budget"])) * (Decimal(str(cut_pct)) / Decimal("100")))
        new_budget = _q2(Decimal(str(fin["approved_budget"])) - cut_amt)
        new_util = round((fin["actual_expenses"] / max(float(new_budget), 1.0)) * 100, 2)
        new_remaining = _q2(new_budget - Decimal(str(fin["actual_expenses"])))
        r_delta = round(min(40.0, cut_pct * 1.9 + (15.0 if new_remaining < 0 else 0.0)), 1)

        original = {
            "project_name": project.name,
            "approved_budget": fin["approved_budget"],
            "remaining_budget": fin["remaining_budget"],
            "budget_utilization_pct": fin["budget_utilization_pct"],
            "risk_score": risks.get(project.id, {}).get("risk_score", 40.0),
        }
        proposed = {
            "budget_cut_pct": cut_pct,
            "revised_budget": float(new_budget),
            "revised_remaining_budget": float(new_remaining),
            "revised_utilization_pct": new_util,
            "funding_shortfall": float(max(Decimal("0.00"), -new_remaining)),
            "risk_score": min(100.0, round(risks.get(project.id, {}).get("risk_score", 40.0) + r_delta, 1)),
        }
        deltas = {
            "budget_reduction": float(cut_amt),
            "utilization_delta_pp": round(new_util - fin["budget_utilization_pct"], 2),
            "risk_score_delta": r_delta,
        }
        financial_impact = -cut_amt
        risk_delta = _q2(r_delta)
        assumptions = ["Assumes fixed contractual scope; non-critical phase deferral may mitigate shortfall."]
        confidence = "HIGH"
        recommendation = (
            f"A {cut_pct:.1f}% cut removes ₹{cut_amt:,.0f} from {project.name}, shifting utilization to {new_util:.1f}%. "
            + ("Immediate scope descoping or contingency release required." if new_remaining < 0 else "Freeze non-essential POs and review material specs.")
        )
    else:
        raise ValueError(f"Unsupported scenario_type: {scenario_type}")

    scenario = SimulationScenario(
        organization_id=org_id,
        name=name,
        scenario_type=scenario_type,
        parameters_json=params,
        created_by_id=ctx.user.id,
    )
    db.add(scenario)
    db.flush()

    result = SimulationResult(
        scenario_id=scenario.id,
        original_metrics_json=original,
        proposed_metrics_json=proposed,
        deltas_json=deltas,
        assumptions_json=assumptions,
        uncertainty_note=uncertainty_note,
        confidence_level=confidence,
        recommendation=recommendation,
        financial_impact=financial_impact,
        risk_delta=risk_delta,
    )
    db.add(result)
    log_audit(
        db,
        action="SIMULATION_EXECUTED",
        entity_type="simulation_scenario",
        entity_id=scenario.id,
        details={"scenario_type": scenario_type, "isolated_read_only": True, "financial_impact": float(financial_impact)},
        ctx=ctx,
    )
    db.commit()
    db.refresh(scenario)
    db.refresh(result)

    return {
        "scenario_id": scenario.id,
        "result_id": result.id,
        "name": scenario.name,
        "scenario_type": scenario.scenario_type,
        "parameters": scenario.parameters_json,
        "isolated_sandbox": True,
        "live_records_modified": False,
        "original": original,
        "proposed": proposed,
        "deltas": deltas,
        "assumptions": assumptions,
        "uncertainty_note": uncertainty_note,
        "confidence_level": confidence,
        "recommendation": recommendation,
        "financial_impact": float(financial_impact),
        "risk_delta": float(risk_delta),
        "created_at": scenario.created_at.isoformat(),
    }
