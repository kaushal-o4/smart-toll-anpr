"""Concrete repositories, one per aggregate, holding entity-specific queries."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select

from app.models import (AuditLog, Camera, Notification, Report, Setting, Transaction, User, Vehicle,
                        VehicleType, Violation, Wallet, WalletTransaction)
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def by_login(self, login: str) -> User | None:
        """Find a user by username OR email (login form accepts both), case-insensitive."""
        login = login.strip().lower()
        return self.db.scalars(select(User).where(
            (func.lower(User.username) == login) | (func.lower(User.email) == login))).first()

    def by_email(self, email: str) -> User | None:
        return self.db.scalars(select(User).where(func.lower(User.email) == email.strip().lower())).first()


class VehicleTypeRepository(BaseRepository[VehicleType]):
    model = VehicleType


class VehicleRepository(BaseRepository[Vehicle]):
    model = Vehicle

    def by_number(self, number: str) -> Vehicle | None:
        """Look up a registered vehicle by its normalised plate number."""
        return self.db.scalars(select(Vehicle).where(Vehicle.vehicle_number == number)).unique().first()

    def all_numbers(self) -> list[str]:
        return list(self.db.scalars(select(Vehicle.vehicle_number)).all())


class WalletRepository(BaseRepository[Wallet]):
    model = Wallet

    def for_vehicle(self, vehicle_id: int) -> Wallet | None:
        return self.db.scalars(select(Wallet).where(Wallet.vehicle_id == vehicle_id)).first()


class WalletTxnRepository(BaseRepository[WalletTransaction]):
    model = WalletTransaction


class CameraRepository(BaseRepository[Camera]):
    model = Camera


class TransactionRepository(BaseRepository[Transaction]):
    model = Transaction

    def recent_at_other_camera(self, plate: str, camera_id: int, since: datetime) -> Transaction | None:
        """Same plate seen at a *different* camera after `since` -> cloned-plate suspicion."""
        return self.db.scalars(select(Transaction).where(
            Transaction.vehicle_number == plate, Transaction.camera_id != camera_id,
            Transaction.created_at >= since).order_by(Transaction.created_at.desc())).unique().first()

    def recent(self, limit: int) -> list[Transaction]:
        return list(self.db.scalars(select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id.desc())
                                    .limit(limit)).unique().all())


class ViolationRepository(BaseRepository[Violation]):
    model = Violation

    def for_transaction(self, txn_id: int) -> list[Violation]:
        return list(self.db.scalars(select(Violation).where(Violation.transaction_id == txn_id)).unique().all())


class NotificationRepository(BaseRepository[Notification]):
    model = Notification

    def visible_to(self, user_id: int):
        """Base select of notifications a user can see: their own + broadcasts."""
        return select(Notification).where((Notification.user_id.is_(None)) | (Notification.user_id == user_id))

    def unread_count(self, user_id: int) -> int:
        stmt = select(func.count(Notification.id)).where(
            ((Notification.user_id.is_(None)) | (Notification.user_id == user_id)), Notification.is_read.is_(False))
        return self.db.scalar(stmt) or 0


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog


class ReportRepository(BaseRepository[Report]):
    model = Report


class SettingRepository(BaseRepository[Setting]):
    model = Setting

    def as_dict(self) -> dict[str, str]:
        return {s.key: s.value for s in self.db.scalars(select(Setting)).all()}

    def upsert(self, key: str, value: str) -> Setting:
        row = self.get_by(key=key)
        if row:
            row.value = value
        else:
            row = Setting(key=key, value=value)
            self.db.add(row)
        self.db.flush()
        return row


def day_bounds(day: datetime) -> tuple[datetime, datetime]:
    """Return [start, end) datetimes of the calendar day containing `day`."""
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)
