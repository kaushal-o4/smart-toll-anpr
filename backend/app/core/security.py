"""Security primitives: bcrypt password hashing and JWT tokens.

* Passwords are never stored in plain text - only bcrypt hashes (salted, slow
  by design, so brute-forcing a leaked DB is expensive).
* JWTs are signed with HS256 using SECRET_KEY. Each token carries a `type`
  claim (access / refresh / reset) so one kind cannot be used as another.
* Logout adds the token's `jti` to an in-memory deny-list.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

_revoked_jtis: set[str] = set()


def hash_password(password: str) -> str:
    """Return a bcrypt hash (cost 12) of the given password."""
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Constant-time comparison of a password with its stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _encode(payload: dict[str, Any], expires: timedelta) -> str:
    """Add standard claims (iat, exp, jti) and sign the token."""
    now = datetime.now(timezone.utc)
    data = {**payload, "iat": now, "exp": now + expires, "jti": uuid.uuid4().hex}
    return jwt.encode(data, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: int, role: str, remember_me: bool = False) -> tuple[str, int]:
    """Create an access token. Returns (token, lifetime_in_seconds).

    remember_me=True gives a 7-day token, otherwise 8 hours (CONTRACT.md).
    """
    expires = (timedelta(days=settings.REMEMBER_ME_EXPIRE_DAYS) if remember_me
               else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    token = _encode({"sub": str(user_id), "role": role, "type": "access", "rm": remember_me}, expires)
    return token, int(expires.total_seconds())


def create_refresh_token(user_id: int, remember_me: bool = False) -> str:
    """Create a long-lived refresh token used only at /auth/refresh."""
    return _encode({"sub": str(user_id), "type": "refresh", "rm": remember_me},
                   timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS))


def create_reset_token(user_id: int, password_hash: str) -> str:
    """Create a password-reset token.

    It embeds a fragment of the current password hash, so once the password
    is changed the token automatically becomes invalid (single use).
    """
    return _encode({"sub": str(user_id), "type": "reset", "ph": password_hash[-12:]},
                   timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES))


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any] | None:
    """Verify signature/expiry/type of a token; return its claims or None if invalid."""
    try:
        claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if claims.get("type") != expected_type or claims.get("jti") in _revoked_jtis:
        return None
    return claims


def revoke_token(token: str) -> None:
    """Put a token's jti on the deny-list (used by /auth/logout)."""
    claims = decode_token(token, "access")
    if claims:
        _revoked_jtis.add(claims["jti"])
