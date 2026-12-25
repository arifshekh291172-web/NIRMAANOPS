from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.projects import Milestone, Project, Task, TaskDependency

TWO_DP = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def recalculate_project_completion(db: Session, project_id: str) -> Decimal:
    """Computes weighted task completion rather than a naive average."""
    tasks = db.execute(select(Task).where(Task.project_id == project_id)).scalars().all()
    if not tasks:
        pct = Decimal("0.00")
    else:
        total_weight = sum((Decimal(str(t.weight)) for t in tasks), Decimal("0"))
        if total_weight <= 0:
            pct = Decimal("0.00")
        else:
            weighted_sum = sum(
                (Decimal(str(t.completion_pct)) * Decimal(str(t.weight)) for t in tasks),
                Decimal("0"),
            )
            pct = _q2(weighted_sum / total_weight)

    project = db.get(Project, project_id)
    if project:
        project.completion_pct = min(Decimal("100.00"), max(Decimal("0.00"), pct))
    return pct


def get_project_schedule_health(db: Session, project_id: str, as_of: date | None = None) -> Dict[str, Any]:
    today = as_of or date.today()
    project = db.get(Project, project_id)
    tasks = db.execute(select(Task).where(Task.project_id == project_id)).scalars().all()
    milestones = db.execute(select(Milestone).where(Milestone.project_id == project_id)).scalars().all()
    deps = db.execute(
        select(TaskDependency).where(TaskDependency.task_id.in_([t.id for t in tasks] or ["__none__"]))
    ).scalars().all()

    task_map = {t.id: t for t in tasks}
    delayed_tasks: List[Dict[str, Any]] = []
    blocked_tasks: List[Dict[str, Any]] = []

    planned_weighted = Decimal("0")
    actual_weighted = Decimal("0")
    total_weight = Decimal("0")

    for t in tasks:
        w = Decimal(str(t.weight))
        total_weight += w
        actual_weighted += Decimal(str(t.completion_pct)) * w

        if today >= t.planned_end:
            expected_pct = Decimal("100")
        elif today <= t.planned_start:
            expected_pct = Decimal("0")
        else:
            span = max((t.planned_end - t.planned_start).days, 1)
            elapsed = (today - t.planned_start).days
            expected_pct = Decimal(str((elapsed / span) * 100))
        planned_weighted += expected_pct * w

        is_delayed = (t.status != "COMPLETED" and t.planned_end < today) or (
            t.status == "DELAYED"
        )
        if is_delayed:
            days_late = max((today - t.planned_end).days, 0)
            delayed_tasks.append(
                {
                    "task_id": t.id,
                    "code": t.code,
                    "title": t.title,
                    "planned_end": t.planned_end.isoformat(),
                    "days_overdue": days_late,
                    "completion_pct": float(t.completion_pct),
                    "is_critical_path": t.is_critical_path,
                    "site_id": t.site_id,
                }
            )

    for d in deps:
        pred = task_map.get(d.depends_on_task_id)
        succ = task_map.get(d.task_id)
        if pred and succ and pred.status != "COMPLETED" and succ.status in ("IN_PROGRESS", "NOT_STARTED"):
            if succ.planned_start <= today:
                blocked_tasks.append(
                    {
                        "task_id": succ.id,
                        "task_title": succ.title,
                        "depends_on_task_id": pred.id,
                        "depends_on_title": pred.title,
                        "predecessor_pct": float(pred.completion_pct),
                    }
                )

    actual_pct = float(_q2(actual_weighted / total_weight)) if total_weight > 0 else 0.0
    planned_pct = float(_q2(planned_weighted / total_weight)) if total_weight > 0 else 0.0
    schedule_variance_pct = round(actual_pct - planned_pct, 2)  # negative means behind schedule

    upcoming_milestones = [
        {
            "id": m.id,
            "title": m.title,
            "target_date": m.target_date.isoformat(),
            "status": m.status,
            "is_critical": m.is_critical,
            "days_remaining": (m.target_date - today).days,
        }
        for m in sorted(milestones, key=lambda x: x.target_date)
        if m.status != "COMPLETED"
    ]

    return {
        "project_id": project_id,
        "project_name": project.name if project else "",
        "weighted_completion_pct": actual_pct,
        "planned_completion_pct": planned_pct,
        "schedule_variance_pct": schedule_variance_pct,
        "total_tasks": len(tasks),
        "completed_tasks": sum(1 for t in tasks if t.status == "COMPLETED"),
        "delayed_tasks_count": len(delayed_tasks),
        "delayed_tasks": delayed_tasks,
        "incomplete_dependencies_count": len(blocked_tasks),
        "incomplete_dependencies": blocked_tasks,
        "upcoming_milestones": upcoming_milestones[:5],
    }
