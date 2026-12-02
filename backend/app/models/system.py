"""System tables: notifications, audit logs, generated reports and key/value settings."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import NotificationType, ReportFormat, ReportType, Severity
from app.db.base import Base, CreatedAtMixin, IdMixin


class Notification(IdMixin, CreatedAtMixin, Base):
    """In-app alert. `user_id` NULL means broadcast to every staff member."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(f"type IN {tuple(NotificationType.values())}", name="ck_notification_type"),
        CheckConstraint(f"severity IN {tuple(Severity.values())}", name="ck_notification_severity"),
        Index("ix_notifications_created_at", "created_at"),
    )

    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False, default=NotificationType.INFO.value)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default=Severity.LOW.value)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    link: Mapped[str | None] = mapped_column(String(255))


class AuditLog(IdMixin, CreatedAtMixin, Base):
    """Audit trail row: who did what to which entity, from which IP."""

    __tablename__ = "logs"
    __table_args__ = (Index("ix_logs_created_at", "created_at"),)

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(60))
    details: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(45))


class Report(IdMixin, CreatedAtMixin, Base):
    """Metadata of a generated report file (PDF / Excel / CSV)."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(f"report_type IN {tuple(ReportType.values())}", name="ck_report_type"),
        CheckConstraint(f"format IN {tuple(ReportFormat.values())}", name="ck_report_format"),
    )

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    report_type: Mapped[str] = mapped_column(String(15), nullable=False)
    format: Mapped[str] = mapped_column(String(10), nullable=False)
    date_from: Mapped[date | None] = mapped_column(Date)
    date_to: Mapped[date | None] = mapped_column(Date)
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    generated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)


class Setting(IdMixin, CreatedAtMixin, Base):
    """Runtime-editable configuration (speed limit, GST %, plaza name, fine rules)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
