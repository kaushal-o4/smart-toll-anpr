"""Auth and user schemas (request validation + response shapes)."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.enums import Role
from app.schemas.common import ORMModel

USERNAME_PATTERN = r"^[A-Za-z0-9_.-]{3,60}$"


def _check_password_strength(v: str) -> str:
    """Require 8+ chars with upper, lower and digit (shared by create/reset)."""
    if len(v) < 8 or not any(c.isupper() for c in v) or not any(c.islower() for c in v) \
            or not any(c.isdigit() for c in v):
        raise ValueError("Password must be 8+ chars and include upper, lower case letters and a digit")
    return v


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=160, description="Username or email")
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., max_length=128)

    _strength = field_validator("new_password")(_check_password_strength)


class UserBrief(ORMModel):
    id: int
    full_name: str
    username: str
    email: str
    role: str


class UserOut(UserBrief):
    phone: str | None = None
    is_active: bool
    last_login: datetime | None = None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserBrief


class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    username: str = Field(..., pattern=USERNAME_PATTERN)
    password: str = Field(..., max_length=128)
    role: Role = Role.OPERATOR
    phone: str | None = Field(None, pattern=r"^\+?[0-9 -]{7,20}$")

    _strength = field_validator("password")(_check_password_strength)


class UserUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=120)
    email: EmailStr | None = None
    role: Role | None = None
    phone: str | None = Field(None, pattern=r"^\+?[0-9 -]{7,20}$")
    is_active: bool | None = None
    password: str | None = Field(None, max_length=128)

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str | None) -> str | None:
        return _check_password_strength(v) if v else v
