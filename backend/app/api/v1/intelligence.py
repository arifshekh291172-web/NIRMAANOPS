from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.permissions import AuthContext, require_permissions
from app.models.operations import OperationalEvent, SimulationScenario
from app.services.ai_engine import (
    analyze_resource_optimization,
    compute_project_risk_scores,
    detect_cost_anomalies,
    forecast_workforce_demand,
)
from app.services.assistant_engine import answer_operations_query, get_assistant_status
from app.services.event_engine import EVENT_CATALOG, inject_event
from app.services.simulation_engine import run_what_if_simulation

router = APIRouter(tags=["AI Intelligence & Simulations"])


class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=600)


class SimulationRunRequest(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    scenario_type: str  # WORKER_TRANSFER, MATERIAL_PRICE_CHANGE, DEADLINE_ADVANCE, BUDGET_CUT
    parameters: Dict[str, Any] = Field(default_factory=dict)


class EventInjectRequest(BaseModel):
    event_type: str
    project_id: Optional[str] = None
    site_id: Optional[str] = None
    custom_title: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)


@router.get("/ai/risk-scores")
def get_risk_scores(
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    return compute_project_risk_scores(db, ctx.organization_id)


@router.get("/ai/workforce-forecast")
def get_workforce_forecast(
    weeks: int = Query(default=4, ge=1, le=8),
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    return forecast_workforce_demand(db, ctx.organization_id, weeks=weeks)


@router.get("/ai/cost-anomalies")
def get_cost_anomalies(
    ctx: AuthContext = Depends(require_permissions("finance:read")),
    db: Session = Depends(get_db),
):
    return detect_cost_anomalies(db, ctx.organization_id)


@router.get("/ai/resource-optimization")
def get_resource_optimization(
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    return analyze_resource_optimization(db, ctx.organization_id)


@router.get("/ai/assistant/status")
def assistant_status(ctx: AuthContext = Depends(require_permissions("ai:read"))):
    return get_assistant_status()


@router.post("/ai/assistant")
def query_ai_assistant(
    payload: AssistantQueryRequest,
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    return answer_operations_query(db, ctx, payload.question)


@router.post("/simulations/run")
def run_simulation(
    payload: SimulationRunRequest,
    ctx: AuthContext = Depends(require_permissions("simulations:run")),
    db: Session = Depends(get_db),
):
    try:
        return run_what_if_simulation(db, ctx, payload.name, payload.scenario_type.upper(), payload.parameters)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/simulations/history")
def list_simulation_history(
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    scenarios = db.execute(
        select(SimulationScenario)
        .options(joinedload(SimulationScenario.results))
        .where(SimulationScenario.organization_id == ctx.organization_id)
        .order_by(SimulationScenario.created_at.desc())
        .limit(20)
    ).unique().scalars().all()
    items = []
    for s in scenarios:
        res = s.results[0] if s.results else None
        items.append(
            {
                "scenario_id": s.id,
                "name": s.name,
                "scenario_type": s.scenario_type,
                "parameters": s.parameters_json,
                "created_at": s.created_at.isoformat(),
                "original": res.original_metrics_json if res else {},
                "proposed": res.proposed_metrics_json if res else {},
                "deltas": res.deltas_json if res else {},
                "assumptions": res.assumptions_json if res else [],
                "uncertainty_note": res.uncertainty_note if res else "",
                "confidence_level": res.confidence_level if res else "MEDIUM",
                "recommendation": res.recommendation if res else "",
                "financial_impact": float(res.financial_impact) if res else 0.0,
                "risk_delta": float(res.risk_delta) if res else 0.0,
            }
        )
    return items


@router.get("/events/catalog")
def get_event_catalog(ctx: AuthContext = Depends(require_permissions("ai:read"))):
    return EVENT_CATALOG


@router.get("/events")
def list_operational_events(
    ctx: AuthContext = Depends(require_permissions("ai:read")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(OperationalEvent)
        .where(OperationalEvent.organization_id == ctx.organization_id)
        .order_by(OperationalEvent.created_at.desc())
        .limit(30)
    ).scalars().all()
    return [
        {
            "id": e.id,
            "event_code": e.event_code,
            "event_type": e.event_type,
            "title": e.title,
            "description": e.description,
            "severity": e.severity,
            "is_simulated": e.is_simulated,
            "before_snapshot": e.before_snapshot_json,
            "after_snapshot": e.after_snapshot_json,
            "impacted_projects": e.impacted_projects_json,
            "recommendations": e.recommendations_json,
            "status": e.status,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@router.post("/events/inject")
def trigger_event_injection(
    payload: EventInjectRequest,
    ctx: AuthContext = Depends(require_permissions("events:inject")),
    db: Session = Depends(get_db),
):
    try:
        return inject_event(
            db,
            ctx,
            payload.event_type.upper(),
            payload.parameters,
            project_id=payload.project_id,
            site_id=payload.site_id,
            custom_title=payload.custom_title,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
