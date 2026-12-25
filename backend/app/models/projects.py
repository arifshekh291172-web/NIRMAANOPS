from datetime import date
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import TimestampMixin, UUIDPrimaryKeyMixin


class Project(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_project_org_code"),
        CheckConstraint("completion_pct >= 0 AND completion_pct <= 100", name="ck_project_completion"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    client_name: Mapped[str] = mapped_column(String(180), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_completion_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_completion_date: Mapped[Optional[date]] = mapped_column(Date)
    contract_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    approved_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    manager_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(30), default="PLANNED", nullable=False, index=True)
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)

    organization: Mapped["Organization"] = relationship(back_populates="projects")
    sites: Mapped[List["Site"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    phases: Mapped[List["ProjectPhase"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    milestones: Mapped[List["Milestone"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Site(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "sites"
    __table_args__ = (UniqueConstraint("project_id", "code", name="uq_site_project_code"),)

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    zone: Mapped[Optional[str]] = mapped_column(String(80))
    supervisor_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    target_workforce: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    daily_notes: Mapped[Optional[str]] = mapped_column(Text)
    safety_issues_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="sites")
    tasks: Mapped[List["Task"]] = relationship(back_populates="site")


class ProjectPhase(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "project_phases"

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    planned_start: Mapped[date] = mapped_column(Date, nullable=False)
    planned_end: Mapped[date] = mapped_column(Date, nullable=False)
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("1.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PLANNED", nullable=False)

    project: Mapped["Project"] = relationship(back_populates="phases")
    tasks: Mapped[List["Task"]] = relationship(back_populates="phase", cascade="all, delete-orphan")


class Task(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("completion_pct >= 0 AND completion_pct <= 100", name="ck_task_completion"),
        CheckConstraint("weight > 0", name="ck_task_weight_positive"),
        Index("ix_tasks_project_status", "project_id", "status"),
    )

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phase_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("project_phases.id", ondelete="CASCADE"), nullable=False
    )
    site_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("sites.id", ondelete="SET NULL"))
    parent_task_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    required_skill: Mapped[Optional[str]] = mapped_column(String(80))
    assigned_workforce_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    required_workforce_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    material_notes: Mapped[Optional[str]] = mapped_column(String(255))
    planned_start: Mapped[date] = mapped_column(Date, nullable=False)
    actual_start: Mapped[Optional[date]] = mapped_column(Date)
    planned_end: Mapped[date] = mapped_column(Date, nullable=False)
    actual_end: Mapped[Optional[date]] = mapped_column(Date)
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("10.00"), nullable=False)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    actual_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="NOT_STARTED", nullable=False)
    is_critical_path: Mapped[bool] = mapped_column(default=False, nullable=False)

    phase: Mapped["ProjectPhase"] = relationship(back_populates="tasks")
    site: Mapped[Optional["Site"]] = relationship(back_populates="tasks")


class TaskDependency(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "task_dependencies"
    __table_args__ = (UniqueConstraint("task_id", "depends_on_task_id", name="uq_task_dependency"),)

    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    depends_on_task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(10), default="FS", nullable=False)


class Milestone(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "milestones"

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phase_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("project_phases.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), default="UPCOMING", nullable=False)
    is_critical: Mapped[bool] = mapped_column(default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    project: Mapped["Project"] = relationship(back_populates="milestones")
