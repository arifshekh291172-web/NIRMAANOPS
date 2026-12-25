from dataclasses import dataclass
from typing import Iterable, List, Set

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.auth import Permission, Role, RolePermission, User

bearer_scheme = HTTPBearer(auto_error=False)

# Complete permission catalog
ALL_PERMISSIONS: dict[str, tuple[str, str]] = {
    "dashboard:read": ("dashboard", "View executive command center"),
    "projects:read": ("projects", "View projects, sites, phases, tasks, milestones"),
    "projects:write": ("projects", "Create and update projects, sites, phases, tasks"),
    "sites:progress": ("sites", "Update site daily activities, safety, and task progress"),
    "workforce:read": ("workforce", "View worker profiles, skills, and availability"),
    "workforce:write": ("workforce", "Register/edit workers, verify skills, manage wages"),
    "allocation:read": ("allocation", "View workforce requirements and allocation recommendations"),
    "allocation:write": ("allocation", "Create requirements, run smart allocation, request transfers"),
    "allocation:approve": ("allocation", "Approve and execute workforce allocations/transfers"),
    "attendance:read": ("attendance", "View attendance records and analytics"),
    "attendance:write": ("attendance", "Record attendance and submit corrections"),
    "attendance:approve": ("attendance", "Approve attendance and correction requests"),
    "inventory:read": ("inventory", "View materials, stock levels, suppliers, and POs"),
    "inventory:write": ("inventory", "Adjust stock, record consumption, create POs"),
    "equipment:read": ("equipment", "View equipment fleet, assignments, maintenance"),
    "equipment:write": ("equipment", "Assign equipment, log maintenance, update asset status"),
    "finance:read": ("finance", "View budgets, expenses, payments, funding, financial statements"),
    "finance:write": ("finance", "Submit expenses, manage budgets, record payments/funding"),
    "finance:approve": ("finance", "Approve expenses, budgets, and purchase orders"),
    "ai:read": ("ai", "View forecasting, risk scores, anomalies, resource insights, ask assistant"),
    "simulations:run": ("simulations", "Run isolated what-if simulations"),
    "events:inject": ("events", "Trigger dynamic operational event scenarios"),
    "approvals:read": ("approvals", "View centralized approval queue"),
    "approvals:create": ("approvals", "Submit operational/financial requests for approval"),
    "approvals:decide": ("approvals", "Approve or reject management requests"),
    "reports:read": ("reports", "View analytics and export CSV/PDF reports"),
    "admin:manage": ("admin", "Manage users, roles, org settings, audit logs, demo reset"),
}

ROLE_DEFINITIONS: dict[str, tuple[str, str, List[str]]] = {
    "SUPER_ADMIN": (
        "Super Admin",
        "Full platform governance, user/role administration, settings, and reporting.",
        list(ALL_PERMISSIONS.keys()),
    ),
    "OWNER_DIRECTOR": (
        "Owner / Director",
        "Executive oversight, financial profitability, simulations, and major decision approvals.",
        [
            "dashboard:read",
            "projects:read",
            "workforce:read",
            "allocation:read",
            "allocation:write",
            "allocation:approve",
            "attendance:read",
            "inventory:read",
            "equipment:read",
            "finance:read",
            "finance:approve",
            "ai:read",
            "simulations:run",
            "events:inject",
            "approvals:read",
            "approvals:create",
            "approvals:decide",
            "reports:read",
        ],
    ),
    "PROJECT_MANAGER": (
        "Project Manager",
        "Manage projects, schedules, resource requirements, site allocations, and budgets.",
        [
            "dashboard:read",
            "projects:read",
            "projects:write",
            "sites:progress",
            "workforce:read",
            "allocation:read",
            "allocation:write",
            "allocation:approve",
            "attendance:read",
            "attendance:approve",
            "inventory:read",
            "inventory:write",
            "equipment:read",
            "equipment:write",
            "finance:read",
            "finance:write",
            "ai:read",
            "simulations:run",
            "events:inject",
            "approvals:read",
            "approvals:create",
            "reports:read",
        ],
    ),
    "SITE_SUPERVISOR": (
        "Site Supervisor",
        "Manage daily site attendance, work progress, material consumption, and site issues.",
        [
            "dashboard:read",
            "projects:read",
            "sites:progress",
            "workforce:read",
            "attendance:read",
            "attendance:write",
            "inventory:read",
            "inventory:write",
            "equipment:read",
            "ai:read",
            "approvals:read",
            "approvals:create",
        ],
    ),
    "HR_MANAGER": (
        "HR / Workforce Manager",
        "Manage worker registry, skills verification, availability, shifts, and wages.",
        [
            "dashboard:read",
            "projects:read",
            "workforce:read",
            "workforce:write",
            "allocation:read",
            "allocation:write",
            "attendance:read",
            "attendance:write",
            "attendance:approve",
            "ai:read",
            "approvals:read",
            "approvals:create",
            "reports:read",
        ],
    ),
    "FINANCE_MANAGER": (
        "Finance Manager",
        "Track expenses, manage payments, budgets, funding, and financial approvals.",
        [
            "dashboard:read",
            "projects:read",
            "workforce:read",
            "attendance:read",
            "inventory:read",
            "finance:read",
            "finance:write",
            "finance:approve",
            "ai:read",
            "simulations:run",
            "approvals:read",
            "approvals:create",
            "approvals:decide",
            "reports:read",
        ],
    ),
    "INVENTORY_MANAGER": (
        "Inventory Manager",
        "Manage materials, equipment, stock movements, suppliers, and purchase orders.",
        [
            "dashboard:read",
            "projects:read",
            "inventory:read",
            "inventory:write",
            "equipment:read",
            "equipment:write",
            "ai:read",
            "approvals:read",
            "approvals:create",
            "reports:read",
        ],
    ),
}


@dataclass
class AuthContext:
    user: User
    role_name: str
    organization_id: str
    permissions: Set[str]

    def has(self, permission: str) -> bool:
        return self.role_name == "SUPER_ADMIN" or permission in self.permissions


def get_current_user_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    user = db.execute(
        select(User)
        .options(
            joinedload(User.role)
            .joinedload(Role.role_permissions)
            .joinedload(RolePermission.permission)
        )
        .where(User.id == user_id)
    ).unique().scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated",
        )

    perms = {rp.permission.code for rp in user.role.role_permissions if rp.permission}
    return AuthContext(
        user=user,
        role_name=user.role.name,
        organization_id=user.organization_id,
        permissions=perms,
    )


def require_permissions(*required: str):
    def dependency(ctx: AuthContext = Depends(get_current_user_context)) -> AuthContext:
        missing = [p for p in required if not ctx.has(p)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {', '.join(missing)}",
            )
        return ctx

    return dependency


def require_any_permission(*candidates: str):
    def dependency(ctx: AuthContext = Depends(get_current_user_context)) -> AuthContext:
        if not any(ctx.has(p) for p in candidates):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Requires one of: {', '.join(candidates)}",
            )
        return ctx

    return dependency
