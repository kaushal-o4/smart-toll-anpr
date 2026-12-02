"""Toll transactions (one per vehicle pass) and traffic violations."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import FineStatus, PaymentMethod, Severity, TransactionStatus, ViolationType
from app.db.base import Base, CreatedAtMixin, IdMixin
from app.models.camera import Camera
from app.utils.media import media_url


class Transaction(IdMixin, CreatedAtMixin, Base):
    """A toll charge for one vehicle pass.

    Owner/plate/type are copied (denormalised) so the record stays correct even
    if the vehicle is later edited or deleted - important for financial audit.
    """

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint(f"status IN {tuple(TransactionStatus.values())}", name="ck_txn_status"),
        CheckConstraint(f"payment_method IN {tuple(PaymentMethod.values())}", name="ck_txn_payment_method"),
        CheckConstraint("total_amount >= 0", name="ck_txn_total_nonneg"),
        Index("ix_transactions_created_at", "created_at"),
        Index("ix_transactions_status_created", "status", "created_at"),
    )

    txn_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"), index=True)
    vehicle_number: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False, default="UNKNOWN")
    vehicle_type_code: Mapped[str] = mapped_column(String(20), nullable=False)
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="SET NULL"), index=True)
    toll_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    fine_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    payment_method: Mapped[str] = mapped_column(String(10), nullable=False, default=PaymentMethod.PENDING.value)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default=TransactionStatus.PENDING.value)
    balance_after: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    speed_kmph: Mapped[float | None] = mapped_column(Float)
    plate_image_path: Mapped[str | None] = mapped_column(String(255))
    vehicle_image_path: Mapped[str | None] = mapped_column(String(255))
    confidence: Mapped[float | None] = mapped_column(Float)
    qr_code: Mapped[str | None] = mapped_column(String(255))

    camera: Mapped[Camera | None] = relationship(lazy="joined")

    @property
    def plate_image_url(self) -> str | None:
        """Public URL of the plate crop (files live under /media)."""
        return media_url(self.plate_image_path)

    @property
    def vehicle_image_url(self) -> str | None:
        """Public URL of the full vehicle frame."""
        return media_url(self.vehicle_image_path)


class Violation(IdMixin, CreatedAtMixin, Base):
    """A traffic/security violation (overspeed, cloned plate, blacklisted, stolen, manual fine)."""

    __tablename__ = "violations"
    __table_args__ = (
        CheckConstraint(f"type IN {tuple(ViolationType.values())}", name="ck_violation_type"),
        CheckConstraint(f"status IN {tuple(FineStatus.values())}", name="ck_violation_status"),
        CheckConstraint(f"severity IN {tuple(Severity.values())}", name="ck_violation_severity"),
        CheckConstraint("fine_amount >= 0", name="ck_violation_fine_nonneg"),
        Index("ix_violations_created_at", "created_at"),
    )

    violation_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="SET NULL"), index=True)
    vehicle_number: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False, default="UNKNOWN")
    type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    speed_kmph: Mapped[float | None] = mapped_column(Float)
    speed_limit: Mapped[float | None] = mapped_column(Float)
    fine_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default=FineStatus.UNPAID.value)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default=Severity.LOW.value)
    evidence_image_path: Mapped[str | None] = mapped_column(String(255))
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="SET NULL"), index=True)
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"),
                                                       index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)

    camera: Mapped[Camera | None] = relationship(lazy="joined")

    @property
    def evidence_image_url(self) -> str | None:
        """Public URL of the evidence image."""
        return media_url(self.evidence_image_path)
