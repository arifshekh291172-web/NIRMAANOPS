from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.permissions import AuthContext
from app.core.ws_manager import control_tower_hub
from app.models.projects import Project, Site
from app.models.workforce import (
    Shift,
    Skill,
    Worker,
    WorkerAvailability,
    WorkforceAssignment,
    WorkforceRequirement,
)
from app.services.audit import emit_notification, generate_code, log_audit
from app.services.finance import compute_project_financials

DEFAULT_WEIGHTS = {
    "skill_match": 0.35,
    "availability": 0.25,
    "experience": 0.15,
    "cost_efficiency": 0.15,
    "compatibility": 0.10,
}

PROFICIENCY_BASE = {
    "BEGINNER": 55,
    "INTERMEDIATE": 75,
    "EXPERT": 90,
    "MASTER": 98,
}


def _normalize_weights(custom: Optional[Dict[str, float]]) -> Dict[str, float]:
    raw = {k: float((custom or {}).get(k, v)) for k, v in DEFAULT_WEIGHTS.items()}
    raw = {k: max(0.0, v) for k, v in raw.items()}
    total = sum(raw.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: round(v / total, 4) for k, v in raw.items()}


def detect_assignment_conflicts(
    db: Session,
    worker_id: str,
    target_site_id: str,
    shift_id: str,
    start_date: date,
    end_date: date,
) -> List[Dict[str, Any]]:
    """Checks for overlapping active shifts/assignments at different sites."""
    overlaps = db.execute(
        select(WorkforceAssignment).where(
            WorkforceAssignment.worker_id == worker_id,
            WorkforceAssignment.status == "ACTIVE",
            WorkforceAssignment.start_date <= end_date,
            WorkforceAssignment.end_date >= start_date,
        )
    ).scalars().all()

    conflicts: List[Dict[str, Any]] = []
    for asgn in overlaps:
        site = db.get(Site, asgn.site_id)
        project = db.get(Project, asgn.project_id)
        if asgn.site_id == target_site_id and asgn.shift_id == shift_id:
            conflicts.append(
                {
                    "type": "DUPLICATE_SITE_ASSIGNMENT",
                    "severity": "HIGH",
                    "existing_assignment_id": asgn.id,
                    "existing_site_name": site.name if site else asgn.site_id,
                    "existing_project_name": project.name if project else asgn.project_id,
                    "overlap": f"{asgn.start_date} to {asgn.end_date}",
                    "message": f"Already actively assigned to this exact site & shift ({asgn.start_date}–{asgn.end_date}).",
                }
            )
        elif asgn.shift_id == shift_id:
            conflicts.append(
                {
                    "type": "OVERLAPPING_SHIFT_OTHER_SITE",
                    "severity": "CRITICAL",
                    "existing_assignment_id": asgn.id,
                    "existing_site_id": asgn.site_id,
                    "existing_site_name": site.name if site else asgn.site_id,
                    "existing_project_name": project.name if project else asgn.project_id,
                    "overlap": f"{asgn.start_date} to {asgn.end_date}",
                    "message": (
                        f"Overlapping active shift at {site.name if site else 'another site'} "
                        f"({project.name if project else ''}) — transfer closure required to avoid double-booking."
                    ),
                }
            )
        else:
            conflicts.append(
                {
                    "type": "DIFFERENT_SHIFT_SAME_PERIOD",
                    "severity": "MEDIUM",
                    "existing_assignment_id": asgn.id,
                    "existing_site_name": site.name if site else asgn.site_id,
                    "existing_project_name": project.name if project else asgn.project_id,
                    "overlap": f"{asgn.start_date} to {asgn.end_date}",
                    "message": f"Assigned to a different shift at {site.name if site else 'another site'} — fatigue risk.",
                }
            )

    unavail = db.execute(
        select(WorkerAvailability).where(
            WorkerAvailability.worker_id == worker_id,
            WorkerAvailability.status.in_(("ON_LEAVE", "SICK", "UNAVAILABLE")),
            WorkerAvailability.start_date <= end_date,
            WorkerAvailability.end_date >= start_date,
        )
    ).scalars().all()
    for u in unavail:
        conflicts.append(
            {
                "type": "AVAILABILITY_BLOCK",
                "severity": "CRITICAL",
                "overlap": f"{u.start_date} to {u.end_date}",
                "message": f"Marked {u.status} ({u.reason or 'no reason specified'}).",
            }
        )
    return conflicts


def recommend_workers(
    db: Session,
    requirement: WorkforceRequirement,
    weights: Optional[Dict[str, float]] = None,
    limit: int = 15,
    include_assigned: bool = True,
) -> Dict[str, Any]:
    """Explainable weighted scoring engine — never claims guaranteed optimality."""
    norm_weights = _normalize_weights(weights)
    skill = db.get(Skill, requirement.skill_id)
    site = db.get(Site, requirement.site_id)
    project = db.get(Project, requirement.project_id)
    shift = db.get(Shift, requirement.shift_id)

    duration_days = max((requirement.end_date - requirement.start_date).days + 1, 1)
    fin = compute_project_financials(db, project) if project else {"remaining_budget": 0.0, "budget_utilization_pct": 0.0}
    remaining_budget = Decimal(str(fin["remaining_budget"]))

    workers = db.execute(
        select(Worker)
        .options(joinedload(Worker.skills), joinedload(Worker.primary_skill))
        .where(
            Worker.organization_id == requirement.organization_id,
            Worker.employment_status == "ACTIVE",
        )
    ).unique().scalars().all()

    benchmark_wage = float(requirement.max_daily_wage or (skill.benchmark_daily_wage if skill else 900))
    candidates: List[Dict[str, Any]] = []

    for w in workers:
        if not include_assigned and w.availability_status != "AVAILABLE":
            continue

        # 1. Skill Match Score (0-100)
        ws_match = next((ws for ws in w.skills if ws.skill_id == requirement.skill_id), None)
        if w.primary_skill_id == requirement.skill_id:
            prof_base = ws_match.proficiency_score if ws_match else 82
            verified_bonus = 6 if (ws_match and ws_match.verified) else 0
            skill_score = min(100.0, float(prof_base + verified_bonus))
            skill_label = f"Primary: {skill.name if skill else 'Matched'}"
            if ws_match and ws_match.verified:
                skill_label += " (Verified)"
        elif ws_match:
            skill_score = min(92.0, float(ws_match.proficiency_score) * 0.9)
            skill_label = f"Secondary: {skill.name if skill else 'Matched'} ({ws_match.proficiency_level})"
        elif skill and w.primary_skill and w.primary_skill.category == skill.category:
            skill_score = 45.0
            skill_label = f"Adjacent category ({w.primary_skill.name})"
        else:
            # Skip completely unrelated trades to keep rankings relevant & explainable
            continue

        conflicts = detect_assignment_conflicts(
            db, w.id, requirement.site_id, requirement.shift_id, requirement.start_date, requirement.end_date
        )
        has_critical_conflict = any(c["severity"] == "CRITICAL" and c["type"] == "AVAILABILITY_BLOCK" for c in conflicts)
        has_site_overlap = any(c["type"] == "OVERLAPPING_SHIFT_OTHER_SITE" for c in conflicts)
        has_same_site = any(c["type"] == "DUPLICATE_SITE_ASSIGNMENT" for c in conflicts)

        # 2. Availability Score (0-100)
        if has_critical_conflict or w.availability_status in ("ON_LEAVE", "SICK", "UNAVAILABLE"):
            avail_score = 5.0
            avail_label = w.availability_status
        elif has_same_site:
            avail_score = 0.0
            avail_label = "Already on this site/shift"
        elif w.availability_status == "AVAILABLE" and not has_site_overlap:
            avail_score = 100.0
            avail_label = "Immediately available"
        elif has_site_overlap:
            avail_score = 42.0
            avail_label = "Reassignable (currently on active shift elsewhere)"
        else:
            avail_score = 65.0
            avail_label = w.availability_status

        # 3. Experience Score (0-100)
        exp = float(w.experience_years)
        min_exp = float(requirement.min_experience_years)
        if exp >= min_exp + 6:
            exp_score = 100.0
        elif exp >= min_exp:
            exp_score = min(98.0, 65.0 + (exp - min_exp) * 5.5)
        else:
            exp_score = max(20.0, (exp / max(min_exp, 1.0)) * 60.0)

        # 4. Cost Efficiency Score (0-100)
        wage = Decimal(str(w.daily_wage))
        est_total_cost = (wage * Decimal(str(duration_days))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ratio = float(wage) / max(benchmark_wage, 1.0)
        if ratio <= 0.85:
            cost_score = 100.0
        elif ratio <= 1.0:
            cost_score = 92.0 - (ratio - 0.85) * 60.0
        elif ratio <= 1.25:
            cost_score = 83.0 - (ratio - 1.0) * 140.0
        else:
            cost_score = max(15.0, 48.0 - (ratio - 1.25) * 80.0)

        # 5. Compatibility & Zone Score (0-100)
        zone_match = site and site.zone and w.location_zone.lower() == site.zone.lower()
        compat_score = 95.0 if zone_match else 72.0
        if has_site_overlap:
            compat_score -= 35.0
        elif has_same_site:
            compat_score = 10.0
        if conflicts and any(c["type"] == "DIFFERENT_SHIFT_SAME_PERIOD" for c in conflicts):
            compat_score -= 25.0
        compat_score = max(5.0, min(100.0, compat_score))

        # Total Weighted Score
        total_score = (
            skill_score * norm_weights["skill_match"]
            + avail_score * norm_weights["availability"]
            + exp_score * norm_weights["experience"]
            + cost_score * norm_weights["cost_efficiency"]
            + compat_score * norm_weights["compatibility"]
        )

        # Sender project impact when reassigning
        sender_impact = None
        if w.current_site_id and w.current_site_id != requirement.site_id:
            s_site = db.get(Site, w.current_site_id)
            s_proj = db.get(Project, w.current_project_id) if w.current_project_id else None
            if s_site:
                site_workers = db.execute(
                    select(WorkforceAssignment).where(
                        WorkforceAssignment.site_id == s_site.id,
                        WorkforceAssignment.status == "ACTIVE",
                    )
                ).scalars().all()
                count_now = len(site_workers)
                pct_cov = round(((count_now - 1) / max(s_site.target_workforce, 1)) * 100, 1)
                sender_impact = {
                    "sender_site_id": s_site.id,
                    "sender_site_name": s_site.name,
                    "sender_project_name": s_proj.name if s_proj else "",
                    "current_headcount": count_now,
                    "projected_headcount": max(count_now - 1, 0),
                    "target_workforce": s_site.target_workforce,
                    "projected_coverage_pct": pct_cov,
                    "impact_severity": "HIGH" if pct_cov < 75 else ("MEDIUM" if pct_cov < 90 else "LOW"),
                }

        fits_budget = est_total_cost <= remaining_budget
        explanation_parts = [
            f"{skill_label} ({round(skill_score)}%)",
            f"{avail_label}",
            f"{exp:.1f} yrs experience",
            f"Est. ₹{est_total_cost:,.0f} for {duration_days}d (₹{wage:,.0f}/day)",
        ]
        if zone_match:
            explanation_parts.append(f"Same zone ({w.location_zone})")
        if not fits_budget:
            explanation_parts.append("Exceeds remaining project budget")
        if sender_impact:
            explanation_parts.append(
                f"Transferring reduces {sender_impact['sender_site_name']} coverage to {sender_impact['projected_coverage_pct']}%"
            )

        candidates.append(
            {
                "worker_id": w.id,
                "worker_code": w.worker_code,
                "full_name": w.full_name,
                "designation": w.designation,
                "primary_skill": w.primary_skill.name if w.primary_skill else "",
                "experience_years": exp,
                "daily_wage": float(wage),
                "estimated_total_cost": float(est_total_cost),
                "duration_days": duration_days,
                "location_zone": w.location_zone,
                "availability_status": w.availability_status,
                "current_project_id": w.current_project_id,
                "current_site_id": w.current_site_id,
                "total_score": round(total_score, 1),
                "score_breakdown": {
                    "skill_match": round(skill_score, 1),
                    "availability": round(avail_score, 1),
                    "experience": round(exp_score, 1),
                    "cost_efficiency": round(cost_score, 1),
                    "compatibility": round(compat_score, 1),
                },
                "fits_project_budget": fits_budget,
                "conflicts": conflicts,
                "requires_transfer": has_site_overlap,
                "blocked": has_critical_conflict or has_same_site,
                "sender_impact": sender_impact,
                "explanation": " · ".join(explanation_parts),
                "relevant_skills": [
                    {
                        "skill_id": s.skill_id,
                        "proficiency_level": s.proficiency_level,
                        "proficiency_score": s.proficiency_score,
                        "verified": s.verified,
                    }
                    for s in w.skills
                ],
            }
        )

    candidates.sort(key=lambda c: (not c["blocked"], c["total_score"]), reverse=True)
    needed = max(requirement.required_count - requirement.filled_count, 0)
    top_pick_cost = sum(c["estimated_total_cost"] for c in candidates[:needed] if not c["blocked"])

    return {
        "requirement_id": requirement.id,
        "project_id": requirement.project_id,
        "project_name": project.name if project else "",
        "site_id": requirement.site_id,
        "site_name": site.name if site else "",
        "skill_name": skill.name if skill else "",
        "shift_name": shift.name if shift else "",
        "start_date": requirement.start_date.isoformat(),
        "end_date": requirement.end_date.isoformat(),
        "duration_days": duration_days,
        "required_count": requirement.required_count,
        "filled_count": requirement.filled_count,
        "open_count": needed,
        "weights_used": norm_weights,
        "project_remaining_budget": float(remaining_budget),
        "estimated_cost_for_open_slots": round(top_pick_cost, 2),
        "budget_sufficient": Decimal(str(top_pick_cost)) <= remaining_budget,
        "disclaimer": (
            "Rankings use explainable weighted multi-factor scoring as decision support, "
            "not a guaranteed mathematical optimum. Manager review is required before execution."
        ),
        "candidates": candidates[:limit],
    }


def execute_allocation(
    db: Session,
    requirement: WorkforceRequirement,
    worker_ids: List[str],
    ctx: AuthContext,
    allow_transfer: bool = True,
    approval_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Atomically allocates/transfers approved workers and updates assignments, availability, and audit trail."""
    created: List[Dict[str, Any]] = []
    transferred: List[str] = []
    total_estimated_cost = Decimal("0.00")
    duration_days = max((requirement.end_date - requirement.start_date).days + 1, 1)

    project = db.get(Project, requirement.project_id)
    site = db.get(Site, requirement.site_id)

    for wid in worker_ids:
        worker = db.get(Worker, wid)
        if not worker:
            raise ValueError(f"Worker {wid} not found")

        conflicts = detect_assignment_conflicts(
            db, worker.id, requirement.site_id, requirement.shift_id, requirement.start_date, requirement.end_date
        )
        for c in conflicts:
            if c["type"] == "AVAILABILITY_BLOCK":
                raise ValueError(f"{worker.full_name} is unavailable: {c['message']}")
            if c["type"] == "DUPLICATE_SITE_ASSIGNMENT":
                raise ValueError(f"{worker.full_name} is already assigned to this site and shift.")
            if c["type"] == "OVERLAPPING_SHIFT_OTHER_SITE":
                if not allow_transfer:
                    raise ValueError(f"Double-booking conflict for {worker.full_name}: {c['message']}")
                existing = db.get(WorkforceAssignment, c["existing_assignment_id"])
                if existing:
                    existing.status = "TRANSFERRED"
                    transferred.append(worker.full_name)

        asgn = WorkforceAssignment(
            worker_id=worker.id,
            project_id=requirement.project_id,
            site_id=requirement.site_id,
            shift_id=requirement.shift_id,
            requirement_id=requirement.id,
            approval_id=approval_id,
            start_date=requirement.start_date,
            end_date=requirement.end_date,
            daily_wage_agreed=worker.daily_wage,
            status="ACTIVE",
            assigned_by_id=ctx.user.id,
            notes=f"Allocated via Smart Allocation Engine for requirement {requirement.id[:8]}",
        )
        db.add(asgn)
        worker.current_project_id = requirement.project_id
        worker.current_site_id = requirement.site_id
        worker.availability_status = "ASSIGNED"

        db.add(
            WorkerAvailability(
                worker_id=worker.id,
                start_date=requirement.start_date,
                end_date=requirement.end_date,
                status="ASSIGNED",
                reason=f"Assigned to {site.name if site else requirement.site_id}",
            )
        )

        est_cost = (Decimal(str(worker.daily_wage)) * Decimal(str(duration_days))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_estimated_cost += est_cost
        created.append(
            {
                "worker_id": worker.id,
                "worker_name": worker.full_name,
                "worker_code": worker.worker_code,
                "daily_wage": float(worker.daily_wage),
                "estimated_cost": float(est_cost),
            }
        )

    requirement.filled_count = min(requirement.required_count, requirement.filled_count + len(created))
    requirement.status = "FULFILLED" if requirement.filled_count >= requirement.required_count else "PARTIALLY_FILLED"

    log_audit(
        db,
        action="WORKFORCE_ALLOCATION_EXECUTED",
        entity_type="workforce_requirement",
        entity_id=requirement.id,
        details={
            "site": site.name if site else requirement.site_id,
            "project": project.name if project else requirement.project_id,
            "allocated_count": len(created),
            "transferred_workers": transferred,
            "estimated_labor_cost": float(total_estimated_cost),
        },
        ctx=ctx,
    )
    emit_notification(
        db,
        organization_id=requirement.organization_id,
        title=f"{len(created)} Worker(s) Allocated to {site.name if site else 'Site'}",
        message=(
            f"Projected labor commitment: ₹{total_estimated_cost:,.0f} over {duration_days} days "
            f"({project.name if project else ''})."
            + (f" Transferred: {', '.join(transferred)}." if transferred else "")
        ),
        severity="SUCCESS",
        category="ALLOCATION",
        link_url="/allocation",
    )

    control_tower_hub.broadcast_sync(
        channel="operations",
        event_type="WORKFORCE_ALLOCATED",
        payload={
            "requirement_id": requirement.id,
            "site_name": site.name if site else "",
            "project_name": project.name if project else "",
            "count": len(created),
            "estimated_cost": float(total_estimated_cost),
            "transferred": transferred,
        },
    )

    return {
        "requirement_id": requirement.id,
        "status": requirement.status,
        "allocated": created,
        "transferred_workers": transferred,
        "estimated_labor_cost": float(total_estimated_cost),
        "code": generate_code("ALLOC"),
    }
