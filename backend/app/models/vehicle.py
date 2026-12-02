"""Vehicle registry: tariff classes, registered vehicles, wallets and wallet ledger."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Numeric, String,
                        func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import WalletTxnType
from app.db.base import Base, CreatedAtMixin, IdMixin
from app.utils.timeutil import utcnow


class VehicleType(IdMixin, CreatedAtMixin, Base):
    """Tariff class (CAR, BUS, ...). `toll_amount` is the base toll before GST."""

    __tablename__ = "vehicle_types"
    __table_args__ = (CheckConstraint("toll_amount >= 0", name="ck_vehicle_types_toll_nonneg"),)

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    toll_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    is_exempt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Vehicle(IdMixin, CreatedAtMixin, Base):
    """A registered vehicle with owner details, RC, FASTag and insurance info."""

    __tablename__ = "vehicles"
    __table_args__ = (CheckConstraint("fastag_balance >= 0", name="ck_vehicles_fastag_nonneg"),)

    vehicle_number: Mapped[str] = mapped_column(String(15), unique=True, nullable=False, index=True)
    owner_name: Mapped[str] = mapped_column(String(120), nullable=False)
    owner_phone: Mapped[str | None] = mapped_column(String(20))
    owner_email: Mapped[str | None] = mapped_column(String(160))
    vehicle_type_id: Mapped[int] = mapped_column(ForeignKey("vehicle_types.id", ondelete="RESTRICT"),
                                                 nullable=False, index=True)
    model: Mapped[str | None] = mapped_column(String(80))
    manufacturer: Mapped[str | None] = mapped_column(String(80))
    color: Mapped[str | None] = mapped_column(String(30))
    rc_number: Mapped[str | None] = mapped_column(String(40), unique=True)
    fastag_id: Mapped[str | None] = mapped_column(String(40), unique=True)
    fastag_balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    insurance_number: Mapped[str | None] = mapped_column(String(40))
    insurance_expiry: Mapped[date | None] = mapped_column(Date)
    registration_date: Mapped[date | None] = mapped_column(Date)
    is_blacklisted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_stolen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow,
                                                 server_default=func.current_timestamp(), nullable=False)

    vehicle_type: Mapped[VehicleType] = relationship(lazy="joined")
    wallet: Mapped["Wallet | None"] = relationship(back_populates="vehicle", uselist=False, lazy="joined",
                                                   cascade="all, delete-orphan")

    @property
    def wallet_balance(self) -> Decimal:
        """Convenience for the API: balance of the linked wallet (0 if none)."""
        return self.wallet.balance if self.wallet else Decimal("0")


class Wallet(IdMixin, CreatedAtMixin, Base):
    """Prepaid wallet (secondary payment source after FASTag), one per vehicle."""

    __tablename__ = "wallets"
    __table_args__ = (CheckConstraint("balance >= 0", name="ck_wallets_balance_nonneg"),)

    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), unique=True,
                                            nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow,
                                                 server_default=func.current_timestamp(), nullable=False)

    vehicle: Mapped[Vehicle] = relationship(back_populates="wallet")


class WalletTransaction(IdMixin, CreatedAtMixin, Base):
    """Immutable ledger row for every wallet/FASTag recharge, debit or refund."""

    __tablename__ = "wallet_transactions"
    __table_args__ = (
        CheckConstraint(f"type IN {tuple(WalletTxnType.values())}", name="ck_wallet_txn_type"),
        CheckConstraint("amount >= 0", name="ck_wallet_txn_amount_nonneg"),
    )

    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id", ondelete="CASCADE"), nullable=False,
                                           index=True)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120))
