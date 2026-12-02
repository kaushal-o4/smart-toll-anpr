"""FastAPI dependencies: DB session, current user, role checks, AI API key, pagination.

Dependencies are FastAPI's dependency-injection mechanism: a route declares
`user = Depends(require_role("ADMIN"))` and FastAPI runs the check before the
handler. This keeps security logic in one place instead of in every route.
"""
from __future__ import annotations

import secrets
from typing import Callable, Iterator

from fastapi import Depends, Header, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import Role
from app.core.exceptions import AuthError, PermissionDeniedError
from app.core.security import decode_token
from app.db.session import SessionLocal
from app.models import User
from app.schemas.common import PageParams

bearer = HTTPBearer(auto_error=False, description="JWT from POST /api/v1/auth/login")


def get_db() -> Iterator[Session]:
    """One DB session per request, always closed (and rolled back on error)."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def client_ip(request: Request) -> str | None:
    """Best-effort client IP (honours X-Forwarded-For behind nginx)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:45]
    return request.client.host if request.client else None


def _extract_token(creds: HTTPAuthorizationCredentials | None, token_q: str | None) -> str | None:
    """Token from the Authorization header, or `?token=` (for <img>/download links)."""
    if creds and creds.scheme.lower() == "bearer":
        return creds.credentials
    return token_q


def user_from_token(db: Session, token: str | None) -> User:
    """Validate a JWT and load its active user, or raise 401."""
    if not token:
        raise AuthError("Not authenticated")
    claims = decode_token(token, "access")
    if not claims:
        raise AuthError("Invalid or expired token")
    user = db.get(User, int(claims["sub"]))
    if not user or not user.is_active:
        raise AuthError("User not found or inactive")
    return user


def get_current_user(request: Request, db: Session = Depends(get_db),
                     creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                     token: str | None = Query(None, include_in_schema=False)) -> User:
    """Authenticated user for this request (401 if missing/invalid)."""
    raw = _extract_token(creds, token)
    user = user_from_token(db, raw)
    request.state.user_id = user.id
    request.state.token = raw
    return user


def require_role(*roles: Role | str) -> Callable[..., User]:
    """Dependency factory: allow only users whose role is in `roles` (403 otherwise)."""
    allowed = {str(r.value if isinstance(r, Role) else r) for r in roles}

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise PermissionDeniedError("You do not have permission to perform this action")
        return user

    return _checker


require_admin = require_role(Role.ADMIN)
require_staff = require_role(Role.ADMIN, Role.OPERATOR)


def ai_or_admin(db: Session = Depends(get_db), x_api_key: str | None = Header(None),
                creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User | None:
    """Detection ingestion auth: the AI module's X-API-Key, or an ADMIN JWT.

    Returns None for the AI key (machine caller) or the admin user.
    """
    if x_api_key is not None:
        if secrets.compare_digest(x_api_key, settings.AI_API_KEY):
            return None
        raise AuthError("Invalid API key")
    user = user_from_token(db, _extract_token(creds, None))
    if user.role != Role.ADMIN.value:
        raise PermissionDeniedError("Admin role or X-API-Key required")
    return user


def page_params(page: int = Query(1, ge=1, description="1-based page number"),
                page_size: int = Query(10, ge=1, le=100, description="Items per page (max 100)"),
                search: str | None = Query(None, max_length=100, description="Free-text search"),
                sort_by: str | None = Query(None, max_length=40, description="Column to sort by"),
                sort_order: str = Query("desc", pattern="^(asc|desc)$")) -> PageParams:
    """Shared, validated pagination query parameters."""
    return PageParams(page=page, page_size=page_size, search=search, sort_by=sort_by, sort_order=sort_order)
