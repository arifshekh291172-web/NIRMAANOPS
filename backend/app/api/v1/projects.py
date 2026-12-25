from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.auth import User
from app.models.projects import Milestone, Project, ProjectPhase, Site, Task, TaskDependency
from app.models.workforce import Worker
from app.services.ai_engine import compute_project_risk_scores
from app.services.audit import log_audit
from app.services.finance import compute_project_financials
from app.services.progress import get_project_schedule_health, recalculate_project_completion

router = APIRouter(tags=["Projects & Sites"])

VALID_STATUSES = {"PLANNED", "APPROVED", "ACTIVE", "ON_HOLD", "COMPLETED"}


class ProjectCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=3, max_length=200)
    client_name: str
    location: str
    description: Optional[str] = None
    start_date: date
    expected_completion_date: date
    contract_value: Decimal = Field(ge=0)
    approved_budget: Decimal = Field(ge=0)
    priority: str = "MEDIUM"


class ProjectStatusUpdate(BaseModel):
    status: str


class SiteCreate(BaseModel):
    project_id: str
    code: str
    name: str
    location: str
    zone: Optional[str] = None
    target_workforce: int = Field(default=12, ge=1, le=500)
    status: str = "ACTIVE"


class SiteUpdate(BaseModel):
    daily_notes: Optional[str] = None
    safety_issues_count: Optional[int] = Field(default=None, ge=0)
    target_workforce: Optional[int] = Field(default=None, ge=1)
    status: Optional[str] = None


class TaskUpdate(BaseModel):
    completion_pct: Optional[Decimal] = Field(default=None, ge=0, le=100)
    status: Optional[str] = None
    actual_cost: Optional[Decimal] = Field(default=None, ge=0)
    assigned_workforce_count: Optional[int] = Field(default=None, ge=0)


class TaskCreate(BaseModel):
    phase_id: str
    site_id: Optional[str] = None
    code: str
    title: str
    required_skill: Optional[str] = None
    required_workforce_count: int = Field(default=4, ge=1)
    planned_start: date
    planned_end: date
    weight: Decimal = Field(default=Decimal("10.00"), gt=0)
    estimated_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    is_critical_path: bool = False


@router.get("/projects")
def list_projects(
    status: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("projects:read")),
    db: Session = Depends(get_db),
):
    q = select(Project).where(Project.organization_id == ctx.organization_id)
    if status:
        q = q.where(Project.status == status)
    projects = db.execute(q.order_by(Project.code)).scalars().all()
    risks = {r["project_id"]: r for r in compute_project_risk_scores(db, ctx.organization_id)}
    workers = db.execute(
        select(Worker).where(Worker.organization_id == ctx.organization_id, Worker.employment_status == "ACTIVE")
    ).scalars().all()
    users = {u.id: u.full_name for u in db.execute(select(User).where(User.organization_id == ctx.organization_id)).scalars().all()}
    sites = db.execute(select(Site)).scalars().all()
    can_fin = ctx.has("finance:read")

    items = []
    for p in projects:
        p_sites = [s for s in sites if s.project_id == p.id]
        fin = compute_project_financials(db, p) if can_fin else None
        r = risks.get(p.id, {})
        items.append(
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "client_name": p.client_name,
                "location": p.location,
                "description": p.description,
                "start_date": p.start_date.isoformat(),
                "expected_completion_date": p.expected_completion_date.isoformat(),
                "contract_value": float(p.contract_value) if can_fin else None,
                "approved_budget": float(p.approved_budget) if can_fin else None,
                "actual_expenses": fin["actual_expenses"] if fin else None,
                "remaining_budget": fin["remaining_budget"] if fin else None,
                "budget_utilization_pct": fin["budget_utilization_pct"] if fin else None,
                "manager_name": users.get(p.manager_id, "Unassigned"),
                "status": p.status,
                "priority": p.priority,
                "completion_pct": float(p.completion_pct),
                "site_count": len(p_sites),
                "assigned_workers": sum(1 for w in workers if w.current_project_id == p.id and w.availability_status == "ASSIGNED"),
                "risk_score": r.get("risk_score", 0),
                "risk_level": r.get("risk_level", "LOW"),
            }
        )
    return items


@router.post("/projects", status_code=201)
def create_project(
    payload: ProjectCreate,
    ctx: AuthContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
):
    if payload.expected_completion_date < payload.start_date:
        raise HTTPException(400, "Expected completion date must be on or after start date.")
    p = Project(
        organization_id=ctx.organization_id,
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        client_name=payload.client_name.strip(),
        location=payload.location.strip(),
        description=payload.description,
        start_date=payload.start_date,
        expected_completion_date=payload.expected_completion_date,
        contract_value=payload.contract_value,
        approved_budget=payload.approved_budget,
        manager_id=ctx.user.id,
        status="PLANNED",
        priority=payload.priority,
    )
    db.add(p)
    db.flush()
    log_audit(db, "PROJECT_CREATED", "project", p.id, {"code": p.code, "name": p.name}, ctx=ctx)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "code": p.code, "name": p.name, "status": p.status}


@router.get("/projects/{project_id}")
def get_project_detail(
    project_id: str,
    ctx: AuthContext = Depends(require_permissions("projects:read")),
    db: Session = Depends(get_db),
):
    p = db.get(Project, project_id)
    if not p or p.organization_id != ctx.organization_id:
        raise HTTPException(404, "Project not found")

    sites = db.execute(select(Site).where(Site.project_id == p.id).order_by(Site.code)).scalars().all()
    phases = db.execute(
        select(ProjectPhase).options(joinedload(ProjectPhase.tasks)).where(ProjectPhase.project_id == p.id).order_by(ProjectPhase.sequence_order)
    ).unique().scalars().all()
    milestones = db.execute(select(Milestone).where(Milestone.project_id == p.id).order_by(Milestone.target_date)).scalars().all()
    workers = db.execute(
        select(Worker).options(joinedload(Worker.primary_skill)).where(Worker.current_project_id == p.id, Worker.employment_status == "ACTIVE")
    ).unique().scalars().all()
    task_ids = [t.id for ph in phases for t in ph.tasks]
    deps = db.execute(select(TaskDependency).where(TaskDependency.task_id.in_(task_ids or ["__none__"]))).scalars().all()
    sched = get_project_schedule_health(db, p.id)
    fin = compute_project_financials(db, p) if ctx.has("finance:read") else None
    risk = next((r for r in compute_project_risk_scores(db, ctx.organization_id) if r["project_id"] == p.id), None)

    return {
        "project": {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "client_name": p.client_name,
            "location": p.location,
            "description": p.description,
            "start_date": p.start_date.isoformat(),
            "expected_completion_date": p.expected_completion_date.isoformat(),
            "status": p.status,
            "priority": p.priority,
            "completion_pct": float(p.completion_pct),
            "contract_value": float(p.contract_value) if fin else None,
            "approved_budget": float(p.approved_budget) if fin else None,
        },
        "financials": fin,
        "schedule_health": sched,
        "risk": risk,
        "sites": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "location": s.location,
                "zone": s.zone,
                "status": s.status,
                "target_workforce": s.target_workforce,
                "assigned_workers": sum(1 for w in workers if w.current_site_id == s.id and w.availability_status == "ASSIGNED"),
                "safety_issues_count": s.safety_issues_count,
                "daily_notes": s.daily_notes,
            }
            for s in sites
        ],
        "phases": [
            {
                "id": ph.id,
                "name": ph.name,
                "sequence_order": ph.sequence_order,
                "planned_start": ph.planned_start.isoformat(),
                "planned_end": ph.planned_end.isoformat(),
                "weight": float(ph.weight),
                "status": ph.status,
                "tasks": [
                    {
                        "id": t.id,
                        "code": t.code,
                        "title": t.title,
                        "site_id": t.site_id,
                        "required_skill": t.required_skill,
                        "required_workforce_count": t.required_workforce_count,
                        "assigned_workforce_count": t.assigned_workforce_count,
                        "planned_start": t.planned_start.isoformat(),
                        "planned_end": t.planned_end.isoformat(),
                        "weight": float(t.weight),
                        "estimated_cost": float(t.estimated_cost) if fin else None,
                        "actual_cost": float(t.actual_cost) if fin else None,
                        "completion_pct": float(t.completion_pct),
                        "status": t.status,
                        "is_critical_path": t.is_critical_path,
                        "depends_on": [d.depends_on_task_id for d in deps if d.task_id == t.id],
                    }
                    for t in sorted(ph.tasks, key=lambda x: (x.planned_start, x.code))
                ],
            }
            for ph in phases
        ],
        "milestones": [
            {
                "id": m.id,
                "title": m.title,
                "target_date": m.target_date.isoformat(),
                "actual_date": m.actual_date.isoformat() if m.actual_date else None,
                "status": m.status,
                "is_critical": m.is_critical,
            }
            for m in milestones
        ],
        "assigned_workforce": [
            {
                "id": w.id,
                "worker_code": w.worker_code,
                "full_name": w.full_name,
                "skill": w.primary_skill.name if w.primary_skill else "",
                "availability_status": w.availability_status,
                "daily_wage": float(w.daily_wage),
            }
            for w in workers
        ],
    }


@router.patch("/projects/{project_id}/status")
def update_project_status(
    project_id: str,
    payload: ProjectStatusUpdate,
    ctx: AuthContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
):
    new_status = payload.status.upper()
    if new_status not in VALID_STATUSES:
        raise HTTPException(400, f"Status must be one of {sorted(VALID_STATUSES)}")
    p = db.get(Project, project_id)
    if not p or p.organization_id != ctx.organization_id:
        raise HTTPException(404, "Project not found")
    old = p.status
    p.status = new_status
    if new_status == "COMPLETED":
        p.actual_completion_date = date.today()
    log_audit(db, "PROJECT_STATUS_CHANGED", "project", p.id, {"from": old, "to": new_status}, ctx=ctx)
    db.commit()
    return {"id": p.id, "status": p.status}


@router.post("/projects/{project_id}/tasks", status_code=201)
def create_task(
    project_id: str,
    payload: TaskCreate,
    ctx: AuthContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
):
    p = db.get(Project, project_id)
    if not p or p.organization_id != ctx.organization_id:
        raise HTTPException(404, "Project not found")
    t = Task(
        project_id=project_id,
        phase_id=payload.phase_id,
        site_id=payload.site_id,
        code=payload.code,
        title=payload.title,
        required_skill=payload.required_skill,
        required_workforce_count=payload.required_workforce_count,
        planned_start=payload.planned_start,
        planned_end=payload.planned_end,
        weight=payload.weight,
        estimated_cost=payload.estimated_cost,
        is_critical_path=payload.is_critical_path,
    )
    db.add(t)
    db.flush()
    recalculate_project_completion(db, project_id)
    log_audit(db, "TASK_CREATED", "task", t.id, {"title": t.title, "project_id": project_id}, ctx=ctx)
    db.commit()
    return {"id": t.id, "code": t.code, "title": t.title}


@router.patch("/tasks/{task_id}")
def update_task_progress(
    task_id: str,
    payload: TaskUpdate,
    ctx: AuthContext = Depends(require_permissions("sites:progress")),
    db: Session = Depends(get_db),
):
    t = db.get(Task, task_id)
    if not t:
        raise HTTPException(404, "Task not found")
    if payload.completion_pct is not None:
        t.completion_pct = payload.completion_pct
        if payload.completion_pct >= 100:
            t.status = "COMPLETED"
            t.actual_end = date.today()
        elif payload.completion_pct > 0 and t.status == "NOT_STARTED":
            t.status = "IN_PROGRESS"
            t.actual_start = t.actual_start or date.today()
    if payload.status:
        t.status = payload.status
    if payload.actual_cost is not None and ctx.has("finance:write"):
        t.actual_cost = payload.actual_cost
    if payload.assigned_workforce_count is not None:
        t.assigned_workforce_count = payload.assigned_workforce_count

    new_proj_pct = recalculate_project_completion(db, t.project_id)
    log_audit(
        db,
        "TASK_PROGRESS_UPDATED",
        "task",
        t.id,
        {"completion_pct": float(t.completion_pct), "status": t.status, "project_completion_pct": float(new_proj_pct)},
        ctx=ctx,
    )
    db.commit()
    return {"id": t.id, "completion_pct": float(t.completion_pct), "status": t.status, "project_completion_pct": float(new_proj_pct)}


@router.get("/sites")
def list_sites(
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("projects:read")),
    db: Session = Depends(get_db),
):
    projs = {p.id: p for p in db.execute(select(Project).where(Project.organization_id == ctx.organization_id)).scalars().all()}
    q = select(Site).where(Site.project_id.in_(list(projs.keys()) or ["__none__"]))
    if project_id:
        q = q.where(Site.project_id == project_id)
    sites = db.execute(q.order_by(Site.code)).scalars().all()
    workers = db.execute(
        select(Worker).where(Worker.organization_id == ctx.organization_id, Worker.employment_status == "ACTIVE")
    ).scalars().all()
    users = {u.id: u.full_name for u in db.execute(select(User).where(User.organization_id == ctx.organization_id)).scalars().all()}
    return [
        {
            "id": s.id,
            "code": s.code,
            "name": s.name,
            "project_id": s.project_id,
            "project_name": projs[s.project_id].name if s.project_id in projs else "",
            "location": s.location,
            "zone": s.zone,
            "supervisor_name": users.get(s.supervisor_id, "Unassigned"),
            "target_workforce": s.target_workforce,
            "assigned_workers": sum(1 for w in workers if w.current_site_id == s.id and w.availability_status == "ASSIGNED"),
            "status": s.status,
            "safety_issues_count": s.safety_issues_count,
            "daily_notes": s.daily_notes,
        }
        for s in sites
    ]


@router.post("/sites", status_code=201)
def create_site(
    payload: SiteCreate,
    ctx: AuthContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
):
    p = db.get(Project, payload.project_id)
    if not p or p.organization_id != ctx.organization_id:
        raise HTTPException(404, "Project not found")
    s = Site(
        project_id=payload.project_id,
        code=payload.code.upper(),
        name=payload.name,
        location=payload.location,
        zone=payload.zone,
        target_workforce=payload.target_workforce,
        status=payload.status,
        supervisor_id=ctx.user.id,
    )
    db.add(s)
    db.flush()
    log_audit(db, "SITE_CREATED", "site", s.id, {"code": s.code, "name": s.name}, ctx=ctx)
    db.commit()
    return {"id": s.id, "code": s.code, "name": s.name}


@router.patch("/sites/{site_id}")
def update_site(
    site_id: str,
    payload: SiteUpdate,
    ctx: AuthContext = Depends(require_permissions("sites:progress")),
    db: Session = Depends(get_db),
):
    s = db.get(Site, site_id)
    if not s:
        raise HTTPException(404, "Site not found")
    if payload.daily_notes is not None:
        s.daily_notes = payload.daily_notes
    if payload.safety_issues_count is not None:
        s.safety_issues_count = payload.safety_issues_count
    if payload.target_workforce is not None:
        s.target_workforce = payload.target_workforce
    if payload.status is not None:
        s.status = payload.status
    log_audit(db, "SITE_UPDATED", "site", s.id, {"safety_issues_count": s.safety_issues_count, "status": s.status}, ctx=ctx)
    db.commit()
    return {"id": s.id, "status": s.status, "safety_issues_count": s.safety_issues_count, "daily_notes": s.daily_notes}
