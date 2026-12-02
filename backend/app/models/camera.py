"""ANPR / speed cameras installed at the plaza lanes."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import CameraStatus
from app.db.base import Base, CreatedAtMixin, IdMixin


class Camera(IdMixin, CreatedAtMixin, Base):
    """A camera; `last_heartbeat` is refreshed by the AI module so we can show health."""

    __tablename__ = "cameras"
    __table_args__ = (CheckConstraint(f"status IN {tuple(CameraStatus.values())}", name="ck_cameras_status"),)

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    location: Mapped[str | None] = mapped_column(String(160))
    lane: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(15), nullable=False, default=CameraStatus.ONLINE.value)
    fps: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    resolution: Mapped[str] = mapped_column(String(20), nullable=False, default="1920x1080")
    stream_url: Mapped[str | None] = mapped_column(String(255))
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime)
