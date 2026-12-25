from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import TimestampMixin, UUIDPrimaryKeyMixin


class Skill(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "skills"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    benchmark_daily_wage: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("850.00"), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255))


class Worker(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workers"
    __table_args__ = (
        UniqueConstraint("organization_id", "worker_code", name="uq_worker_org_code"),
        CheckConstraint("daily_wage >= 0", name="ck_worker_wage_non_negative"),
        Index("ix_workers_skill_avail", "primary_skill_id", "availability_status"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    worker_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(140), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160))
    designation: Mapped[str] = mapped_column(String(100), nullable=False)
    primary_skill_id: Mapped[str] = mapped_column(String(36), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False)
    experience_years: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=Decimal("2.0"), nullable=False)
    daily_wage: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    location_zone: Mapped[str] = mapped_column(String(80), default="Central", nullable=False)
    availability_status: Mapped[str] = mapped_column(String(30), default="AVAILABLE", nullable=False, index=True)
    employment_status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    current_project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"))
    current_site_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("sites.id", ondelete="SET NULL"))
    joined_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    primary_skill: Mapped["Skill"] = relationship()
    skills: Mapped[List["WorkerSkill"]] = relationship(back_populates="worker", cascade="all, delete-orphan")
    assignments: Mapped[List["WorkforceAssignment"]] = relationship(back_populates="worker")


class WorkerSkill(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "worker_skills"
    __table_args__ = (UniqueConstraint("worker_id", "skill_id", name="uq_worker_skill"),)

    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    skill_id: Mapped[str] = mapped_column(String(36), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    proficiency_level: Mapped[str] = mapped_column(String(30), default="INTERMEDIATE", nullable=False)
    proficiency_score: Mapped[int] = mapped_column(Integer, default=75, nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    worker: Mapped["Worker"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship()


class WorkerAvailability(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "worker_availability"
    __table_args__ = (Index("ix_worker_avail_dates", "worker_id", "start_date", "end_date"),)

    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(255))


class Shift(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "shifts"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    overtime_multiplier: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("1.50"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Attendance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("worker_id", "attendance_date", "shift_id", name="uq_attendance_worker_date_shift"),
        Index("ix_attendance_site_date", "site_id", "attendance_date"),
    )

    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id", ondelete="CASCADE"), nullable=False)
    shift_id: Mapped[str] = mapped_column(String(36), ForeignKey("shifts.id", ondelete="RESTRICT"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # PRESENT, ABSENT, HALF_DAY, LEAVE, OVERTIME
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("0.00"), nullable=False)
    wage_earned: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    recorded_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    approved_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255))


class AttendanceCorrection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "attendance_corrections"

    attendance_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("attendance.id", ondelete="CASCADE"), nullable=False
    )
    requested_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    old_status: Mapped[str] = mapped_column(String(20), nullable=False)
    requested_status: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING", nullable=False)
    reviewed_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class WorkforceRequirement(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workforce_requirements"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id", ondelete="CASCADE"), nullable=False)
    skill_id: Mapped[str] = mapped_column(String(36), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False)
    shift_id: Mapped[str] = mapped_column(String(36), ForeignKey("shifts.id", ondelete="RESTRICT"), nullable=False)
    requested_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    required_count: Mapped[int] = mapped_column(Integer, nullable=False)
    filled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_experience_years: Mapped[Decimal] = mapped_column(Numeric(4, 1), default=Decimal("1.0"), nullable=False)
    max_daily_wage: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="HIGH", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="OPEN", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)


class WorkforceAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workforce_assignments"
    __table_args__ = (
        Index("ix_assignment_worker_dates", "worker_id", "start_date", "end_date", "status"),
    )

    worker_id: Mapped[str] = mapped_column(String(36), ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), ForeignKey("sites.id", ondelete="CASCADE"), nullable=False)
    shift_id: Mapped[str] = mapped_column(String(36), ForeignKey("shifts.id", ondelete="RESTRICT"), nullable=False)
    requirement_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("workforce_requirements.id", ondelete="SET NULL")
    )
    approval_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("approvals.id", ondelete="SET NULL"))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    daily_wage_agreed: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(25), default="ACTIVE", nullable=False)  # ACTIVE, COMPLETED, TRANSFERRED, CANCELLED
    assigned_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    worker: Mapped["Worker"] = relationship(back_populates="assignments")
