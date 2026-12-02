"""Authentication use-cases: login, refresh, logout, forgot/reset password."""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.exceptions import AuthError, BadRequestError
from app.core.security import (create_access_token, create_refresh_token, create_reset_token, decode_token,
                               hash_password, revoke_token, verify_password)
from app.models import User
from app.repositories.repos import UserRepository
from app.services.audit_service import log_action
from app.services.email_service import email_service
from app.utils.timeutil import utcnow

logger = logging.getLogger("tollvision.auth")
# A real bcrypt hash to compare against when the user does not exist, so the
# response time does not reveal whether a username is valid (timing attack).
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def _token_response(user: User, remember_me: bool) -> dict:
    """Build the contract's {access_token, refresh_token, ..., user} response."""
    access, expires_in = create_access_token(user.id, user.role, remember_me)
    return {"access_token": access, "refresh_token": create_refresh_token(user.id, remember_me),
            "token_type": "bearer", "expires_in": expires_in,
            "user": {"id": user.id, "full_name": user.full_name, "username": user.username,
                     "email": user.email, "role": user.role}}


def login(db: Session, username: str, password: str, remember_me: bool, ip: str | None) -> dict:
    """Verify credentials (username or email) and issue tokens. Failures are audited."""
    user = UserRepository(db).by_login(username)
    if not user:
        verify_password(password, _DUMMY_HASH)
        log_action(db, "LOGIN_FAILED", "user", None, {"username": username}, None, ip)
        db.commit()
        raise AuthError("Invalid username or password")
    if not verify_password(password, user.hashed_password):
        log_action(db, "LOGIN_FAILED", "user", user.id, {"username": username}, user.id, ip)
        db.commit()
        raise AuthError("Invalid username or password")
    if not user.is_active:
        raise AuthError("Account is disabled. Contact the administrator.")
    user.last_login = utcnow()
    log_action(db, "LOGIN", "user", user.id, {"remember_me": remember_me}, user.id, ip)
    db.commit()
    return _token_response(user, remember_me)


def refresh(db: Session, refresh_token: str) -> dict:
    """Exchange a valid refresh token for a new token pair."""
    claims = decode_token(refresh_token, "refresh")
    if not claims:
        raise AuthError("Invalid or expired refresh token")
    user = UserRepository(db).get(int(claims["sub"]))
    if not user or not user.is_active:
        raise AuthError("User not found or inactive")
    return _token_response(user, bool(claims.get("rm")))


def logout(db: Session, token: str, user: User, ip: str | None) -> None:
    """Revoke the current access token and audit the logout."""
    revoke_token(token)
    log_action(db, "LOGOUT", "user", user.id, None, user.id, ip)
    db.commit()


def forgot_password(db: Session, email: str, ip: str | None) -> str:
    """Create a reset token and 'e-mail' it (mock). Always returns the same generic message,
    so attackers cannot discover which e-mails are registered."""
    user = UserRepository(db).by_email(email)
    if user and user.is_active:
        token = create_reset_token(user.id, user.hashed_password)
        logger.info("Password reset token for %s: %s", user.email, token)
        email_service.send(db, user.email, "TollVision password reset",
                           f"Use this link to reset your password: /reset-password?token={token}")
        log_action(db, "PASSWORD_RESET_REQUEST", "user", user.id, None, user.id, ip)
        db.commit()
    return "If the e-mail is registered, a password reset link has been sent."


def reset_password(db: Session, token: str, new_password: str, ip: str | None) -> str:
    """Validate the reset token (signature, expiry, not already used) and set the new password."""
    claims = decode_token(token, "reset")
    if not claims:
        raise BadRequestError("Invalid or expired reset token")
    user = UserRepository(db).get(int(claims["sub"]))
    if not user or user.hashed_password[-12:] != claims.get("ph"):
        raise BadRequestError("Invalid or already used reset token")
    user.hashed_password = hash_password(new_password)
    log_action(db, "PASSWORD_RESET", "user", user.id, None, user.id, ip)
    db.commit()
    return "Password has been reset. You can now log in."
