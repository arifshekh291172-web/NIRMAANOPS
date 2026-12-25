from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Approval(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "approvals"
    __table_args__ = (Index("ix_approvals_status_type", "status", "request_type"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    request_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    request_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # WORKFORCE_TRANSFER, WORKFORCE_ALLOCATION, BUDGET_INCREASE, PURCHASE_REQUEST, EXPENSE_APPROVAL, SCHEDULE_CHANGE, MATERIAL_ALLOCATION
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"))
    site_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("sites.id", ondelete="SET NULL"))
    requester_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    approver_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    financial_impact: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    operational_impact_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    supporting_explanation: Mapped[Optional[str]] = mapped_column(Text)
    execution_payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(25), default="REQUESTED", nullable=False)  # REQUESTED, UNDER_REVIEW, APPROVED, REJECTED
    decision_notes: Mapped[Optional[str]] = mapped_column(Text)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    history: Mapped[List["ApprovalHistory"]] = relationship(
        back_populates="approval", cascade="all, delete-orphan"
    )


class ApprovalHistory(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "approval_history"

    approval_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("approvals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[Optional[str]] = mapped_column(String(25))
    to_status: Mapped[str] = mapped_column(String(25), nullable=False)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    approval: Mapped["Approval"] = relationship(back_populates="history")


class Notification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "notifications"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    target_role: Mapped[Optional[str]] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)  # INFO, WARNING, CRITICAL, SUCCESS
    category: Mapped[str] = mapped_column(String(40), default="OPERATIONS", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    link_url: Mapped[Optional[str]] = mapped_column(String(255))


class OperationalEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "operational_events"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    event_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="HIGH", nullable=False)
    project_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"))
    site_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("sites.id", ondelete="SET NULL"))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    before_snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    after_snapshot_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    impacted_projects_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    recommendations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    triggered_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(25), default="ACTIVE", nullable=False)  # ACTIVE, MITIGATED, RESOLVED


class SimulationScenario(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "simulation_scenarios"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(40), nullable=False)  # WORKER_TRANSFER, MATERIAL_PRICE_CHANGE, DEADLINE_ADVANCE, BUDGET_CUT
    parameters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))

    results: Mapped[List["SimulationResult"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan"
    )


class SimulationResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "simulation_results"

    scenario_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("simulation_scenarios.id", ondelete="CASCADE"), nullable=False
    )
    original_metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    proposed_metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    deltas_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    assumptions_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    uncertainty_note: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    financial_impact: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    risk_delta: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)

    scenario: Mapped["SimulationScenario"] = relationship(back_populates="results")


class AuditLog(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_entity_time", "entity_type", "created_at"),)

    organization_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="SET NULL")
    )
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    actor_email: Mapped[Optional[str]] = mapped_column(String(180))
    actor_role: Mapped[Optional[str]] = mapped_column(String(60))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36))
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
