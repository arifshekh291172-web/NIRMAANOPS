from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import AuthContext, get_current_user_context
from app.core.security import (
    create_access_token,
    create_refresh_token_pair,
    hash_token,
    verify_password,
)
from app.models.auth import Organization, RefreshToken, Role, RolePermission, User
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=4, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


def _serialize_user(user: User, perms: list[str], org: Optional[Organization] = None) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "title": user.title,
        "role": user.role.name,
        "role_display": user.role.display_name,
        "organization_id": user.organization_id,
        "organization_name": org.name if org else "",
        "currency": org.currency if org else "INR",
        "permissions": sorted(perms),
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


def _issue_session(db: Session, user: User, response: Response, request: Request) -> dict:
    settings = get_settings()
    perms = [rp.permission.code for rp in user.role.role_permissions if rp.permission]
    org = db.get(Organization, user.organization_id)
    access_token, access_exp = create_access_token(
        subject=user.id,
        role=user.role.name,
        organization_id=user.organization_id,
        email=user.email,
    )
    raw_refresh, refresh_hash, refresh_exp = create_refresh_token_pair()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=refresh_exp,
            user_agent=(request.headers.get("User-Agent") or "")[:240],
        )
    )
    user.last_login_at = datetime.now(timezone.utc)
    response.set_cookie(
        key="nirmaan_refresh",
        value=raw_refresh,
        httponly=True,
        samesite="lax",
        secure=(settings.ENVIRONMENT.lower() == "production"),
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_at": access_exp.isoformat(),
        "user": _serialize_user(user, perms, org),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.execute(
        select(User)
        .options(
            joinedload(User.role)
            .joinedload(Role.role_permissions)
            .joinedload(RolePermission.permission)
        )
        .where(User.email == payload.email.strip().lower())
    ).unique().scalar_one_or_none()

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    session_data = _issue_session(db, user, response, request)
    log_audit(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "role": user.role.name},
        organization_id=user.organization_id,
    )
    db.commit()
    return session_data


@router.post("/refresh")
def refresh_session(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    db: Session = Depends(get_db),
):
    raw_token = (payload.refresh_token if payload and payload.refresh_token else None) or request.cookies.get(
        "nirmaan_refresh"
    )
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing")

    token_hash = hash_token(raw_token)
    rt = db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not rt or rt.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token revoked or invalid")
    exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    user = db.execute(
        select(User)
        .options(
            joinedload(User.role)
            .joinedload(Role.role_permissions)
            .joinedload(RolePermission.permission)
        )
        .where(User.id == rt.user_id)
    ).unique().scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive")

    session_data = _issue_session(db, user, response, request)
    rt.revoked_at = now
    rt.replaced_by_hash = hash_token(session_data["refresh_token"])
    db.commit()
    return session_data


@router.post("/logout")
def logout(request: Request, response: Response, payload: Optional[RefreshRequest] = None, db: Session = Depends(get_db)):
    raw_token = (payload.refresh_token if payload and payload.refresh_token else None) or request.cookies.get(
        "nirmaan_refresh"
    )
    if raw_token:
        rt = db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))).scalar_one_or_none()
        if rt and not rt.revoked_at:
            rt.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie("nirmaan_refresh", path="/api/v1/auth")
    return {"status": "logged_out"}


@router.get("/me")
def me(ctx: AuthContext = Depends(get_current_user_context), db: Session = Depends(get_db)):
    org = db.get(Organization, ctx.organization_id)
    return _serialize_user(ctx.user, list(ctx.permissions), org)


@router.get("/demo-directory")
def demo_directory(db: Session = Depends(get_db)):
    """Public list of role display metadata for demo sign-in picker (no passwords or secrets exposed)."""
    users = db.execute(
        select(User).options(joinedload(User.role)).where(User.email.like("%@nirmaanops.demo"))
    ).unique().scalars().all()
    order = [
        "OWNER_DIRECTOR",
        "SUPER_ADMIN",
        "PROJECT_MANAGER",
        "SITE_SUPERVISOR",
        "HR_MANAGER",
        "FINANCE_MANAGER",
        "INVENTORY_MANAGER",
    ]
    users_sorted = sorted(users, key=lambda u: order.index(u.role.name) if u.role.name in order else 99)
    return [
        {
            "email": u.email,
            "full_name": u.full_name,
            "title": u.title,
            "role": u.role.name,
            "role_display": u.role.display_name,
        }
        for u in users_sorted
        if u.email not in ("pm2@nirmaanops.demo", "sup2@nirmaanops.demo")
    ]
