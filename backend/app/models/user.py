"""User accounts (system staff: admins and toll-booth operators)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import Role
from app.db.base import Base, CreatedAtMixin, IdMixin
from app.utils.timeutil import utcnow


class User(IdMixin, CreatedAtMixin, Base):
    """A login-able staff member. Role drives RBAC (ADMIN can manage everything)."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"role IN {tuple(Role.values())}", name="ck_users_role"),)

    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=Role.OPERATOR.value)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    last_login: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow,
                                                 server_default=func.current_timestamp(), nullable=False)
