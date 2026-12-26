from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.v1 import (
    allocation,
    approvals,
    auth,
    dashboard,
    finance,
    intelligence,
    projects,
    reports_admin,
    resources,
    workforce,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import configure_logging
from app.core.middleware import SecurityAndLoggingMiddleware, SensitiveEndpointRateLimiter
from app.core.ws_manager import control_tower_hub
from app.models.auth import Organization
from app.models.projects import Project
from app.seed.demo_data import seed_database

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger("nirmaanops.startup")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure schema exists & populate initial realistic demo dataset if empty
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        has_org = db.execute(select(Organization)).scalars().first()
        has_proj = db.execute(select(Project)).scalars().first()
        if not has_org:
            logger.info("Empty database detected; seeding realistic NIRMAANOPS demo dataset...")
            seed_database(db, reset=False)
        elif not has_proj:
            logger.warning("Organization found without projects; repairing demo dataset...")
            seed_database(db, reset=True)
    finally:
        db.close()
    yield


app = FastAPI(
    title="NIRMAANOPS API",
    description="Construction operations backend for projects, sites, workforce scheduling, inventory, financials, and approvals.",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityAndLoggingMiddleware)
app.add_middleware(SensitiveEndpointRateLimiter, max_requests_per_minute=settings.RATE_LIMIT_REQUESTS_PER_MINUTE)

API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(workforce.router, prefix=API_PREFIX)
app.include_router(allocation.router, prefix=API_PREFIX)
app.include_router(resources.router, prefix=API_PREFIX)
app.include_router(finance.router, prefix=API_PREFIX)
app.include_router(intelligence.router, prefix=API_PREFIX)
app.include_router(approvals.router, prefix=API_PREFIX)
app.include_router(reports_admin.router, prefix=API_PREFIX)


@app.get("/api/v1/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database_dialect": settings.db_dialect_label,
        "ws_connections": control_tower_hub.active_connections,
    }


@app.websocket("/ws/control-tower")
async def control_tower_websocket(websocket: WebSocket):
    await control_tower_hub.connect(websocket)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"channel": "system", "event_type": "PONG"})
    except WebSocketDisconnect:
        await control_tower_hub.disconnect(websocket)
    except Exception:
        await control_tower_hub.disconnect(websocket)
