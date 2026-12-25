from datetime import datetime, timezone
import random
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.permissions import AuthContext
from app.core.ws_manager import control_tower_hub
from app.models.operations import AuditLog, Notification


def generate_code(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d%H%M")
    rand = random.randint(100, 999)
    return f"{prefix}-{stamp}-{rand}"


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ctx: Optional[AuthContext] = None,
    organization_id: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id or (ctx.organization_id if ctx else None),
        actor_id=ctx.user.id if ctx else None,
        actor_email=ctx.user.email if ctx else "system",
        actor_role=ctx.role_name if ctx else "SYSTEM",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details_json=details or {},
    )
    db.add(entry)
    return entry


def emit_notification(
    db: Session,
    organization_id: str,
    title: str,
    message: str,
    severity: str = "INFO",
    category: str = "OPERATIONS",
    target_role: Optional[str] = None,
    user_id: Optional[str] = None,
    link_url: Optional[str] = None,
    is_simulated: bool = False,
    broadcast: bool = True,
) -> Notification:
    notif = Notification(
        organization_id=organization_id,
        user_id=user_id,
        target_role=target_role,
        title=title,
        message=message,
        severity=severity,
        category=category,
        is_simulated=is_simulated,
        link_url=link_url,
    )
    db.add(notif)
    if broadcast:
        control_tower_hub.broadcast_sync(
            channel="notifications",
            event_type=category,
            payload={
                "title": title,
                "message": message,
                "severity": severity,
                "category": category,
                "link_url": link_url,
            },
            is_simulated=is_simulated,
        )
    return notif
