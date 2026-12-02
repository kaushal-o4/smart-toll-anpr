"""Auth endpoints: login, refresh, logout, current user, forgot/reset password."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user, get_db
from app.core.rate_limit import login_limiter
from app.models import User
from app.schemas.auth import (ForgotPasswordRequest, LoginRequest, RefreshRequest, ResetPasswordRequest,
                              TokenResponse, UserOut)
from app.schemas.common import Message
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse, summary="Log in with username/e-mail and password",
             description="Returns a JWT access token (8 h, or 7 days with remember_me) and a refresh token. "
                         "Rate-limited to 5 attempts per minute per IP.")
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    login_limiter.hit(ip or "unknown")
    return auth_service.login(db, body.username, body.password, body.remember_me, ip)


@router.post("/refresh", response_model=TokenResponse, summary="Exchange a refresh token for new tokens")
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    return auth_service.refresh(db, body.refresh_token)


@router.post("/forgot-password", response_model=Message, summary="Request a password reset link (mock e-mail)")
def forgot_password(body: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    login_limiter.hit(f"forgot:{client_ip(request)}")
    return {"message": auth_service.forgot_password(db, str(body.email), client_ip(request))}


@router.post("/reset-password", response_model=Message, summary="Set a new password using a reset token")
def reset_password(body: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    return {"message": auth_service.reset_password(db, body.token, body.new_password, client_ip(request))}


@router.get("/me", response_model=UserOut, summary="Current logged-in user")
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", response_model=Message, summary="Log out (revokes the current access token)")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.logout(db, request.state.token, user, client_ip(request))
    return {"message": "Logged out successfully"}
