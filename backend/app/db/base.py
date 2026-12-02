"""Declarative base and shared column mixins for all ORM models."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from app.utils.timeutil import utcnow


class Base(DeclarativeBase):
    """Root class every model inherits; holds the shared metadata."""


class IdMixin:
    """Integer auto-increment primary key (CONTRACT: every table has `id`)."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, sort_order=-100)


class CreatedAtMixin:
    """`created_at` timestamp, set by Python (so seeders can backdate) with a DB default as backup."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, server_default=func.current_timestamp(), nullable=False
    )
