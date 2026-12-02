"""Wallet / FASTag balances: listing, history, recharge and debit."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import NotificationType, WalletTxnType
from app.core.exceptions import NotFoundError
from app.models import Vehicle, VehicleType, Wallet, WalletTransaction
from app.repositories.base import paginate
from app.repositories.repos import VehicleRepository, WalletTxnRepository
from app.services import notification_service
from app.services.audit_service import log_action
from app.services.sms_service import sms_service
from app.utils.timeutil import utcnow

TWO = Decimal("0.01")


def ensure_wallet(db: Session, vehicle: Vehicle) -> Wallet:
    """Return the vehicle's wallet, creating an empty one if missing."""
    if vehicle.wallet is None:
        vehicle.wallet = Wallet(vehicle_id=vehicle.id, balance=Decimal("0"))
        db.flush()
    return vehicle.wallet


def debit_wallet(db: Session, wallet: Wallet, amount: Decimal, reference: str) -> WalletTransaction:
    """Subtract `amount` from a wallet and write a DEBIT ledger row (caller checked the balance)."""
    wallet.balance = (Decimal(wallet.balance) - amount).quantize(TWO)
    wallet.updated_at = utcnow()
    row = WalletTransaction(wallet_id=wallet.id, type=WalletTxnType.DEBIT.value, amount=amount,
                            balance_after=wallet.balance, reference=reference)
    return WalletTxnRepository(db).add(row)


def to_out(v: Vehicle) -> dict:
    """Flatten a vehicle + wallet into the /wallets row shape."""
    return {"vehicle_id": v.id, "vehicle_number": v.vehicle_number, "owner_name": v.owner_name,
            "vehicle_type_code": v.vehicle_type.code if v.vehicle_type else "", "fastag_id": v.fastag_id,
            "fastag_balance": float(v.fastag_balance or 0), "wallet_balance": float(v.wallet_balance or 0),
            "updated_at": (v.wallet.updated_at if v.wallet else v.updated_at)}


def list_wallets(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
                 sort_order: str) -> dict:
    """Paginated balances of all vehicles (low balances can be sorted to the top)."""
    stmt = select(Vehicle).outerjoin(Wallet, Wallet.vehicle_id == Vehicle.id).join(VehicleType)
    data = paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[Vehicle.vehicle_number, Vehicle.owner_name, Vehicle.fastag_id],
                    sort_by=sort_by, sort_order=sort_order, default_sort=Vehicle.id,
                    sortable={"vehicle_number": Vehicle.vehicle_number, "owner_name": Vehicle.owner_name,
                              "fastag_balance": Vehicle.fastag_balance, "wallet_balance": Wallet.balance,
                              "updated_at": Wallet.updated_at})
    data["items"] = [to_out(v) for v in data["items"]]
    return data


def history(db: Session, vehicle_id: int, page: int, page_size: int, sort_order: str) -> dict:
    """Paginated wallet ledger of one vehicle."""
    vehicle = VehicleRepository(db).get(vehicle_id)
    if not vehicle:
        raise NotFoundError("Vehicle not found")
    wallet = ensure_wallet(db, vehicle)
    db.commit()
    stmt = select(WalletTransaction).where(WalletTransaction.wallet_id == wallet.id)
    return paginate(db, stmt, page=page, page_size=page_size, sort_order=sort_order,
                    default_sort=WalletTransaction.id, sortable={"created_at": WalletTransaction.created_at})


def recharge(db: Session, vehicle_id: int, amount: float, target: str, method: str,
             user_id: int | None, ip: str | None) -> dict:
    """Top up either the wallet or the FASTag balance and record it in the ledger."""
    vehicle = VehicleRepository(db).get(vehicle_id)
    if not vehicle:
        raise NotFoundError("Vehicle not found")
    wallet = ensure_wallet(db, vehicle)
    amt = Decimal(str(amount)).quantize(TWO)
    if target == "FASTAG":
        vehicle.fastag_balance = (Decimal(vehicle.fastag_balance or 0) + amt).quantize(TWO)
        balance_after = vehicle.fastag_balance
    else:
        wallet.balance = (Decimal(wallet.balance or 0) + amt).quantize(TWO)
        balance_after = wallet.balance
    wallet.updated_at = utcnow()
    WalletTxnRepository(db).add(WalletTransaction(
        wallet_id=wallet.id, type=WalletTxnType.RECHARGE.value, amount=amt, balance_after=balance_after,
        reference=f"{target} recharge via {method}"))
    notification_service.notify(db, "Recharge successful",
                                f"Rs {amt} added to {target.title()} of {vehicle.vehicle_number}",
                                NotificationType.SUCCESS)
    sms_service.send(db, vehicle.owner_phone,
                     f"TollVision: Rs {amt} credited to your {target.title()} ({vehicle.vehicle_number}). "
                     f"Balance Rs {balance_after}.")
    log_action(db, "WALLET_RECHARGE", "vehicle", vehicle.id,
               {"amount": float(amt), "target": target, "method": method}, user_id, ip)
    db.commit()
    return {"wallet_balance": float(wallet.balance), "fastag_balance": float(vehicle.fastag_balance),
            "message": "Recharge successful"}


