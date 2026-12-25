from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.projects import Project, Site
from app.models.workforce import (
    Attendance,
    AttendanceCorrection,
    Shift,
    Skill,
    Worker,
    WorkerAvailability,
    WorkerSkill,
    WorkforceAssignment,
)
from app.services.allocation_engine import detect_assignment_conflicts
from app.services.audit import log_audit

router = APIRouter(tags=["Workforce & Attendance"])


class WorkerCreate(BaseModel):
    worker_code: str
    full_name: str
    phone: str
    email: Optional[str] = None
    designation: str
    primary_skill_id: str
    experience_years: Decimal = Field(default=Decimal("2.0"), ge=0)
    daily_wage: Decimal = Field(ge=0)
    location_zone: str = "Pune-West"


class WorkerUpdate(BaseModel):
    designation: Optional[str] = None
    daily_wage: Optional[Decimal] = Field(default=None, ge=0)
    availability_status: Optional[str] = None
    location_zone: Optional[str] = None
    notes: Optional[str] = None


class VerifySkillRequest(BaseModel):
    skill_id: str
    proficiency_level: str = "EXPERT"
    proficiency_score: int = Field(default=85, ge=1, le=100)


class TransferWorkerRequest(BaseModel):
    target_site_id: str
    shift_id: str
    start_date: date
    end_date: date
    close_existing: bool = True


class AttendanceEntry(BaseModel):
    worker_id: str
    project_id: str
    site_id: str
    shift_id: str
    attendance_date: date
    status: str  # PRESENT, ABSENT, HALF_DAY, LEAVE, OVERTIME
    overtime_hours: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None


class BulkAttendanceRequest(BaseModel):
    entries: List[AttendanceEntry]


class CorrectionRequest(BaseModel):
    attendance_id: str
    requested_status: str
    reason: str = Field(min_length=4)


class CorrectionDecision(BaseModel):
    decision: str  # APPROVED, REJECTED


@router.get("/meta/skills-shifts")
def get_skills_and_shifts(
    ctx: AuthContext = Depends(require_permissions("workforce:read")),
    db: Session = Depends(get_db),
):
    skills = db.execute(select(Skill).order_by(Skill.name)).scalars().all()
    shifts = db.execute(select(Shift).where(Shift.organization_id == ctx.organization_id)).scalars().all()
    return {
        "skills": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "category": s.category,
                "benchmark_daily_wage": float(s.benchmark_daily_wage),
            }
            for s in skills
        ],
        "shifts": [
            {
                "id": sh.id,
                "code": sh.code,
                "name": sh.name,
                "start_time": sh.start_time.strftime("%H:%M"),
                "end_time": sh.end_time.strftime("%H:%M"),
                "overtime_multiplier": float(sh.overtime_multiplier),
            }
            for sh in shifts
        ],
    }


@router.get("/workers")
def list_workers(
    q: Optional[str] = Query(None),
    skill_id: Optional[str] = Query(None),
    skill_name: Optional[str] = Query(None),
    availability: Optional[str] = Query(None),
    site_id: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("workforce:read")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Worker)
        .options(joinedload(Worker.primary_skill), joinedload(Worker.skills).joinedload(WorkerSkill.skill))
        .where(Worker.organization_id == ctx.organization_id)
    )
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(Worker.full_name.ilike(term) | Worker.worker_code.ilike(term) | Worker.designation.ilike(term))
    if skill_id:
        stmt = stmt.where(Worker.primary_skill_id == skill_id)
    if availability:
        stmt = stmt.where(Worker.availability_status == availability.upper())
    if site_id:
        stmt = stmt.where(Worker.current_site_id == site_id)
    if project_id:
        stmt = stmt.where(Worker.current_project_id == project_id)

    workers = db.execute(stmt.order_by(Worker.worker_code)).unique().scalars().all()
    if skill_name:
        sn = skill_name.strip().lower()
        workers = [
            w for w in workers
            if (w.primary_skill and sn in w.primary_skill.name.lower())
            or any(ws.skill and sn in ws.skill.name.lower() for ws in w.skills)
        ]

    projects = {p.id: p.name for p in db.execute(select(Project).where(Project.organization_id == ctx.organization_id)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}

    return [
        {
            "id": w.id,
            "worker_code": w.worker_code,
            "full_name": w.full_name,
            "phone": w.phone,
            "email": w.email,
            "designation": w.designation,
            "primary_skill_id": w.primary_skill_id,
            "primary_skill": w.primary_skill.name if w.primary_skill else "",
            "experience_years": float(w.experience_years),
            "daily_wage": float(w.daily_wage),
            "location_zone": w.location_zone,
            "availability_status": w.availability_status,
            "employment_status": w.employment_status,
            "current_project_id": w.current_project_id,
            "current_project_name": projects.get(w.current_project_id) if w.current_project_id else None,
            "current_site_id": w.current_site_id,
            "current_site_name": sites.get(w.current_site_id) if w.current_site_id else None,
            "joined_date": w.joined_date.isoformat(),
            "skills": [
                {
                    "skill_id": ws.skill_id,
                    "skill_name": ws.skill.name if ws.skill else "",
                    "proficiency_level": ws.proficiency_level,
                    "proficiency_score": ws.proficiency_score,
                    "verified": ws.verified,
                }
                for ws in w.skills
            ],
        }
        for w in workers
    ]


@router.get("/workers/{worker_id}")
def get_worker_detail(
    worker_id: str,
    ctx: AuthContext = Depends(require_permissions("workforce:read")),
    db: Session = Depends(get_db),
):
    w = db.execute(
        select(Worker)
        .options(joinedload(Worker.primary_skill), joinedload(Worker.skills).joinedload(WorkerSkill.skill))
        .where(Worker.id == worker_id, Worker.organization_id == ctx.organization_id)
    ).unique().scalar_one_or_none()
    if not w:
        raise HTTPException(404, "Worker not found")

    att = db.execute(
        select(Attendance).where(Attendance.worker_id == w.id).order_by(Attendance.attendance_date.desc()).limit(30)
    ).scalars().all()
    asgns = db.execute(
        select(WorkforceAssignment).where(WorkforceAssignment.worker_id == w.id).order_by(WorkforceAssignment.start_date.desc())
    ).scalars().all()
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    projects = {p.id: p.name for p in db.execute(select(Project)).scalars().all()}

    total_wages = sum((Decimal(str(a.wage_earned)) for a in att), Decimal("0.00"))
    present_days = sum(1 for a in att if a.status in ("PRESENT", "OVERTIME"))
    att_pct = round((present_days / max(len(att), 1)) * 100, 1) if att else 0.0

    return {
        "worker": {
            "id": w.id,
            "worker_code": w.worker_code,
            "full_name": w.full_name,
            "phone": w.phone,
            "email": w.email,
            "designation": w.designation,
            "primary_skill": w.primary_skill.name if w.primary_skill else "",
            "experience_years": float(w.experience_years),
            "daily_wage": float(w.daily_wage),
            "location_zone": w.location_zone,
            "availability_status": w.availability_status,
            "current_project_name": projects.get(w.current_project_id) if w.current_project_id else None,
            "current_site_name": sites.get(w.current_site_id) if w.current_site_id else None,
            "joined_date": w.joined_date.isoformat(),
            "skills": [
                {
                    "skill_id": ws.skill_id,
                    "skill_name": ws.skill.name if ws.skill else "",
                    "proficiency_level": ws.proficiency_level,
                    "proficiency_score": ws.proficiency_score,
                    "verified": ws.verified,
                }
                for ws in w.skills
            ],
        },
        "attendance_summary": {"records": len(att), "present_days": present_days, "attendance_pct": att_pct, "recent_wages_earned": float(total_wages)},
        "attendance_history": [
            {
                "id": a.id,
                "date": a.attendance_date.isoformat(),
                "status": a.status,
                "overtime_hours": float(a.overtime_hours),
                "wage_earned": float(a.wage_earned),
                "site_name": sites.get(a.site_id, ""),
                "is_approved": a.is_approved,
            }
            for a in att
        ],
        "assignment_history": [
            {
                "id": a.id,
                "project_name": projects.get(a.project_id, ""),
                "site_name": sites.get(a.site_id, ""),
                "start_date": a.start_date.isoformat(),
                "end_date": a.end_date.isoformat(),
                "daily_wage_agreed": float(a.daily_wage_agreed),
                "status": a.status,
            }
            for a in asgns
        ],
    }


@router.post("/workers", status_code=201)
def create_worker(
    payload: WorkerCreate,
    ctx: AuthContext = Depends(require_permissions("workforce:write")),
    db: Session = Depends(get_db),
):
    w = Worker(
        organization_id=ctx.organization_id,
        worker_code=payload.worker_code.strip().upper(),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email,
        designation=payload.designation.strip(),
        primary_skill_id=payload.primary_skill_id,
        experience_years=payload.experience_years,
        daily_wage=payload.daily_wage,
        location_zone=payload.location_zone,
        availability_status="AVAILABLE",
        employment_status="ACTIVE",
        joined_date=date.today(),
    )
    db.add(w)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Worker code already exists in this organization.")

    db.add(
        WorkerSkill(
            worker_id=w.id,
            skill_id=payload.primary_skill_id,
            proficiency_level="INTERMEDIATE",
            proficiency_score=75,
            verified=False,
        )
    )
    log_audit(db, "WORKER_REGISTERED", "worker", w.id, {"code": w.worker_code, "name": w.full_name}, ctx=ctx)
    db.commit()
    return {"id": w.id, "worker_code": w.worker_code, "full_name": w.full_name}


@router.patch("/workers/{worker_id}")
def update_worker(
    worker_id: str,
    payload: WorkerUpdate,
    ctx: AuthContext = Depends(require_permissions("workforce:write")),
    db: Session = Depends(get_db),
):
    w = db.get(Worker, worker_id)
    if not w or w.organization_id != ctx.organization_id:
        raise HTTPException(404, "Worker not found")
    if payload.designation is not None:
        w.designation = payload.designation
    if payload.daily_wage is not None:
        w.daily_wage = payload.daily_wage
    if payload.availability_status is not None:
        w.availability_status = payload.availability_status
    if payload.location_zone is not None:
        w.location_zone = payload.location_zone
    if payload.notes is not None:
        w.notes = payload.notes
    log_audit(db, "WORKER_UPDATED", "worker", w.id, payload.model_dump(exclude_none=True, mode="json"), ctx=ctx)
    db.commit()
    return {"id": w.id, "status": "updated"}


@router.post("/workers/{worker_id}/verify-skill")
def verify_worker_skill(
    worker_id: str,
    payload: VerifySkillRequest,
    ctx: AuthContext = Depends(require_permissions("workforce:write")),
    db: Session = Depends(get_db),
):
    w = db.get(Worker, worker_id)
    if not w or w.organization_id != ctx.organization_id:
        raise HTTPException(404, "Worker not found")
    ws = db.execute(
        select(WorkerSkill).where(WorkerSkill.worker_id == worker_id, WorkerSkill.skill_id == payload.skill_id)
    ).scalar_one_or_none()
    if ws:
        ws.verified = True
        ws.proficiency_level = payload.proficiency_level
        ws.proficiency_score = payload.proficiency_score
        ws.verified_by_id = ctx.user.id
        ws.verified_at = datetime.now(timezone.utc)
    else:
        db.add(
            WorkerSkill(
                worker_id=worker_id,
                skill_id=payload.skill_id,
                proficiency_level=payload.proficiency_level,
                proficiency_score=payload.proficiency_score,
                verified=True,
                verified_by_id=ctx.user.id,
                verified_at=datetime.now(timezone.utc),
            )
        )
    log_audit(db, "SKILL_VERIFIED", "worker", w.id, {"skill_id": payload.skill_id}, ctx=ctx)
    db.commit()
    return {"status": "verified"}


@router.post("/workers/{worker_id}/transfer")
def transfer_worker(
    worker_id: str,
    payload: TransferWorkerRequest,
    ctx: AuthContext = Depends(require_permissions("allocation:approve")),
    db: Session = Depends(get_db),
):
    w = db.get(Worker, worker_id)
    if not w or w.organization_id != ctx.organization_id:
        raise HTTPException(404, "Worker not found")
    target_site = db.get(Site, payload.target_site_id)
    if not target_site:
        raise HTTPException(404, "Target site not found")

    conflicts = detect_assignment_conflicts(db, w.id, target_site.id, payload.shift_id, payload.start_date, payload.end_date)
    for c in conflicts:
        if c["type"] == "AVAILABILITY_BLOCK":
            raise HTTPException(409, c["message"])
        if c["type"] == "DUPLICATE_SITE_ASSIGNMENT":
            raise HTTPException(409, c["message"])
        if c["type"] == "OVERLAPPING_SHIFT_OTHER_SITE":
            if not payload.close_existing:
                raise HTTPException(409, f"Double-booking prevented: {c['message']}")
            existing = db.get(WorkforceAssignment, c["existing_assignment_id"])
            if existing:
                existing.status = "TRANSFERRED"

    asgn = WorkforceAssignment(
        worker_id=w.id,
        project_id=target_site.project_id,
        site_id=target_site.id,
        shift_id=payload.shift_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        daily_wage_agreed=w.daily_wage,
        status="ACTIVE",
        assigned_by_id=ctx.user.id,
        notes="Direct manager transfer",
    )
    db.add(asgn)
    w.current_project_id = target_site.project_id
    w.current_site_id = target_site.id
    w.availability_status = "ASSIGNED"
    log_audit(db, "WORKER_TRANSFERRED", "worker", w.id, {"target_site": target_site.name}, ctx=ctx)
    db.commit()
    return {"assignment_id": asgn.id, "worker_id": w.id, "target_site_name": target_site.name}


# ---------- Attendance ----------

def _calc_wage(worker: Worker, status: str, ot_hours: Decimal, mult: Decimal) -> Decimal:
    daily = Decimal(str(worker.daily_wage))
    if status == "PRESENT":
        return daily
    if status == "HALF_DAY":
        return (daily * Decimal("0.5")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if status == "OVERTIME":
        hourly = daily / Decimal("8")
        return (daily + hourly * ot_hours * mult).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return Decimal("0.00")


@router.get("/attendance")
def list_attendance(
    attendance_date: Optional[date] = Query(None),
    site_id: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    days: int = Query(default=14, ge=1, le=90),
    ctx: AuthContext = Depends(require_permissions("attendance:read")),
    db: Session = Depends(get_db),
):
    q = select(Attendance)
    if attendance_date:
        q = q.where(Attendance.attendance_date == attendance_date)
    else:
        q = q.where(Attendance.attendance_date >= date.today() - timedelta(days=days))
    if site_id:
        q = q.where(Attendance.site_id == site_id)
    if project_id:
        q = q.where(Attendance.project_id == project_id)
    rows = db.execute(q.order_by(Attendance.attendance_date.desc()).limit(400)).scalars().all()
    workers = {w.id: w for w in db.execute(select(Worker).where(Worker.organization_id == ctx.organization_id)).scalars().all()}
    sites = {s.id: s.name for s in db.execute(select(Site)).scalars().all()}
    shifts = {sh.id: sh.name for sh in db.execute(select(Shift)).scalars().all()}

    return [
        {
            "id": r.id,
            "worker_id": r.worker_id,
            "worker_code": workers[r.worker_id].worker_code if r.worker_id in workers else "",
            "worker_name": workers[r.worker_id].full_name if r.worker_id in workers else "",
            "site_id": r.site_id,
            "site_name": sites.get(r.site_id, ""),
            "shift_id": r.shift_id,
            "shift_name": shifts.get(r.shift_id, ""),
            "attendance_date": r.attendance_date.isoformat(),
            "status": r.status,
            "overtime_hours": float(r.overtime_hours),
            "wage_earned": float(r.wage_earned),
            "is_approved": r.is_approved,
            "is_simulated": r.is_simulated,
            "notes": r.notes,
        }
        for r in rows
        if r.worker_id in workers
    ]


@router.get("/attendance/analytics")
def attendance_analytics(
    days: int = Query(default=28, ge=7, le=90),
    site_id: Optional[str] = Query(None),
    ctx: AuthContext = Depends(require_permissions("attendance:read")),
    db: Session = Depends(get_db),
):
    since = date.today() - timedelta(days=days)
    q = select(Attendance).where(Attendance.attendance_date >= since)
    if site_id:
        q = q.where(Attendance.site_id == site_id)
    rows = db.execute(q).scalars().all()

    by_date: dict[str, dict[str, int]] = defaultdict(lambda: {"present": 0, "absent": 0, "half_day": 0, "leave": 0, "overtime": 0})
    total_wages = Decimal("0.00")
    totals = {"PRESENT": 0, "ABSENT": 0, "HALF_DAY": 0, "LEAVE": 0, "OVERTIME": 0}
    for r in rows:
        k = r.attendance_date.isoformat()
        by_date[k][r.status.lower()] = by_date[k].get(r.status.lower(), 0) + 1
        totals[r.status] = totals.get(r.status, 0) + 1
        total_wages += Decimal(str(r.wage_earned))

    total_recs = len(rows) or 1
    att_rate = round(((totals["PRESENT"] + totals["OVERTIME"] + totals["HALF_DAY"] * 0.5) / total_recs) * 100, 1)
    return {
        "days": days,
        "total_records": len(rows),
        "attendance_rate_pct": att_rate,
        "absence_rate_pct": round((totals["ABSENT"] / total_recs) * 100, 1),
        "total_wage_accrued": float(total_wages),
        "status_totals": totals,
        "daily_trend": [{"date": k, **v} for k, v in sorted(by_date.items())],
    }


@router.post("/attendance", status_code=201)
def record_attendance(
    entry: AttendanceEntry,
    ctx: AuthContext = Depends(require_permissions("attendance:write")),
    db: Session = Depends(get_db),
):
    worker = db.get(Worker, entry.worker_id)
    shift = db.get(Shift, entry.shift_id)
    if not worker or not shift:
        raise HTTPException(404, "Worker or shift not found")

    dup = db.execute(
        select(Attendance).where(
            Attendance.worker_id == entry.worker_id,
            Attendance.attendance_date == entry.attendance_date,
            Attendance.shift_id == entry.shift_id,
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(409, "Duplicate attendance entry prevented for this worker, date, and shift.")

    wage = _calc_wage(worker, entry.status.upper(), entry.overtime_hours, Decimal(str(shift.overtime_multiplier)))
    rec = Attendance(
        worker_id=entry.worker_id,
        project_id=entry.project_id,
        site_id=entry.site_id,
        shift_id=entry.shift_id,
        attendance_date=entry.attendance_date,
        status=entry.status.upper(),
        overtime_hours=entry.overtime_hours,
        wage_earned=wage,
        recorded_by_id=ctx.user.id,
        notes=entry.notes,
    )
    db.add(rec)
    log_audit(db, "ATTENDANCE_RECORDED", "attendance", worker.id, {"date": entry.attendance_date.isoformat(), "status": rec.status}, ctx=ctx)
    db.commit()
    return {"id": rec.id, "wage_earned": float(wage), "status": rec.status}


@router.post("/attendance/bulk", status_code=201)
def record_bulk_attendance(
    payload: BulkAttendanceRequest,
    ctx: AuthContext = Depends(require_permissions("attendance:write")),
    db: Session = Depends(get_db),
):
    saved = 0
    skipped_dups = 0
    for entry in payload.entries:
        dup = db.execute(
            select(Attendance).where(
                Attendance.worker_id == entry.worker_id,
                Attendance.attendance_date == entry.attendance_date,
                Attendance.shift_id == entry.shift_id,
            )
        ).scalar_one_or_none()
        if dup:
            skipped_dups += 1
            continue
        worker = db.get(Worker, entry.worker_id)
        shift = db.get(Shift, entry.shift_id)
        if not worker or not shift:
            continue
        wage = _calc_wage(worker, entry.status.upper(), entry.overtime_hours, Decimal(str(shift.overtime_multiplier)))
        db.add(
            Attendance(
                worker_id=entry.worker_id,
                project_id=entry.project_id,
                site_id=entry.site_id,
                shift_id=entry.shift_id,
                attendance_date=entry.attendance_date,
                status=entry.status.upper(),
                overtime_hours=entry.overtime_hours,
                wage_earned=wage,
                recorded_by_id=ctx.user.id,
                notes=entry.notes,
            )
        )
        saved += 1
    db.commit()
    return {"saved": saved, "skipped_duplicates": skipped_dups}


@router.post("/attendance/{attendance_id}/approve")
def approve_attendance(
    attendance_id: str,
    ctx: AuthContext = Depends(require_permissions("attendance:approve")),
    db: Session = Depends(get_db),
):
    rec = db.get(Attendance, attendance_id)
    if not rec:
        raise HTTPException(404, "Attendance record not found")
    rec.is_approved = True
    rec.approved_by_id = ctx.user.id
    db.commit()
    return {"id": rec.id, "is_approved": True}


@router.get("/attendance/corrections")
def list_corrections(
    ctx: AuthContext = Depends(require_permissions("attendance:read")),
    db: Session = Depends(get_db),
):
    corrs = db.execute(select(AttendanceCorrection).order_by(AttendanceCorrection.created_at.desc()).limit(50)).scalars().all()
    return [
        {
            "id": c.id,
            "attendance_id": c.attendance_id,
            "old_status": c.old_status,
            "requested_status": c.requested_status,
            "reason": c.reason,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
        }
        for c in corrs
    ]


@router.post("/attendance/corrections", status_code=201)
def request_correction(
    payload: CorrectionRequest,
    ctx: AuthContext = Depends(require_permissions("attendance:write")),
    db: Session = Depends(get_db),
):
    rec = db.get(Attendance, payload.attendance_id)
    if not rec:
        raise HTTPException(404, "Attendance record not found")
    c = AttendanceCorrection(
        attendance_id=rec.id,
        requested_by_id=ctx.user.id,
        old_status=rec.status,
        requested_status=payload.requested_status.upper(),
        reason=payload.reason,
        status="PENDING",
    )
    db.add(c)
    db.commit()
    return {"id": c.id, "status": c.status}


@router.post("/attendance/corrections/{correction_id}/decide")
def decide_correction(
    correction_id: str,
    payload: CorrectionDecision,
    ctx: AuthContext = Depends(require_permissions("attendance:approve")),
    db: Session = Depends(get_db),
):
    c = db.get(AttendanceCorrection, correction_id)
    if not c:
        raise HTTPException(404, "Correction not found")
    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(400, "Invalid decision")
    c.status = decision
    c.reviewed_by_id = ctx.user.id
    c.reviewed_at = datetime.now(timezone.utc)
    if decision == "APPROVED":
        rec = db.get(Attendance, c.attendance_id)
        if rec:
            rec.status = c.requested_status
            rec.is_approved = True
            rec.approved_by_id = ctx.user.id
    db.commit()
    return {"id": c.id, "status": c.status}
