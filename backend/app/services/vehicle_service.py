"""Vehicle registry use-cases: search, CRUD, blacklist/stolen flags, tariffs."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import NotificationType, Severity
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import Vehicle, VehicleType, Wallet
from app.repositories.base import paginate
from app.repositories.repos import VehicleRepository, VehicleTypeRepository
from app.services import notification_service
from app.services.audit_service import log_action
from app.services.plate_service import normalize_plate


def _normalize_or_400(number: str) -> str:
    """Validate a plate typed by a user; reject anything that is not an Indian plate."""
    res = normalize_plate(number)
    if not res.valid:
        raise BadRequestError(f"'{number}' is not a valid Indian vehicle number (e.g. MH12AB1234)")
    return res.normalized


def _resolve_type(db: Session, type_id: int | None, code: str | None) -> VehicleType | None:
    repo = VehicleTypeRepository(db)
    vt = repo.get(type_id) if type_id else (repo.get_by(code=code.upper()) if code else None)
    if (type_id or code) and not vt:
        raise BadRequestError("Unknown vehicle type")
    return vt


def list_vehicles(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
                  sort_order: str, vehicle_type: str | None, is_blacklisted: bool | None,
                  is_stolen: bool | None) -> dict:
    stmt = select(Vehicle).join(VehicleType, Vehicle.vehicle_type_id == VehicleType.id)
    if vehicle_type:
        stmt = stmt.where(VehicleType.code == vehicle_type.upper())
    if is_blacklisted is not None:
        stmt = stmt.where(Vehicle.is_blacklisted.is_(is_blacklisted))
    if is_stolen is not None:
        stmt = stmt.where(Vehicle.is_stolen.is_(is_stolen))
    return paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[Vehicle.vehicle_number, Vehicle.owner_name, Vehicle.owner_phone,
                                    Vehicle.model, Vehicle.manufacturer, Vehicle.fastag_id, Vehicle.rc_number],
                    sort_by=sort_by, sort_order=sort_order, default_sort=Vehicle.id,
                    sortable={"vehicle_number": Vehicle.vehicle_number, "owner_name": Vehicle.owner_name,
                              "fastag_balance": Vehicle.fastag_balance, "created_at": Vehicle.created_at,
                              "id": Vehicle.id, "vehicle_type": VehicleType.code})


def get_vehicle(db: Session, vehicle_id: int) -> Vehicle:
    v = VehicleRepository(db).get(vehicle_id)
    if not v:
        raise NotFoundError("Vehicle not found")
    return v


def get_by_number(db: Session, number: str) -> Vehicle:
    v = VehicleRepository(db).by_number(normalize_plate(number).normalized)
    if not v:
        raise NotFoundError("Vehicle not found")
    return v


def create_vehicle(db: Session, data, user_id: int, ip: str | None) -> Vehicle:
    """Register a vehicle with an initial wallet."""
    number = _normalize_or_400(data.vehicle_number)
    if VehicleRepository(db).by_number(number):
        raise ConflictError(f"Vehicle {number} is already registered")
    vt = _resolve_type(db, data.vehicle_type_id, data.vehicle_type)
    if vt is None:
        raise BadRequestError("vehicle_type_id or vehicle_type is required")
    fields = data.model_dump(exclude={"vehicle_number", "vehicle_type", "vehicle_type_id", "wallet_balance"},
                             exclude_none=True)
    v = Vehicle(vehicle_number=number, vehicle_type_id=vt.id, **fields)
    v.fastag_balance = Decimal(str(data.fastag_balance or 0))
    v.wallet = Wallet(balance=Decimal(str(data.wallet_balance or 0)))
    VehicleRepository(db).add(v)
    log_action(db, "VEHICLE_CREATE", "vehicle", v.id, {"vehicle_number": number}, user_id, ip)
    db.commit()
    return v


def update_vehicle(db: Session, vehicle_id: int, data, user_id: int, ip: str | None) -> Vehicle:
    v = get_vehicle(db, vehicle_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("vehicle_number"):
        number = _normalize_or_400(changes.pop("vehicle_number"))
        other = VehicleRepository(db).by_number(number)
        if other and other.id != v.id:
            raise ConflictError(f"Vehicle {number} is already registered")
        v.vehicle_number = number
    vt = _resolve_type(db, changes.pop("vehicle_type_id", None), changes.pop("vehicle_type", None))
    if vt:
        v.vehicle_type_id, v.vehicle_type = vt.id, vt
    for k, val in changes.items():
        if k in ("owner_name", "fastag_balance") and val is None:
            continue
        setattr(v, k, Decimal(str(val)) if k == "fastag_balance" else val)
    log_action(db, "VEHICLE_UPDATE", "vehicle", v.id, changes, user_id, ip)
    db.commit()
    return v


def delete_vehicle(db: Session, vehicle_id: int, user_id: int, ip: str | None) -> None:
    v = get_vehicle(db, vehicle_id)
    log_action(db, "VEHICLE_DELETE", "vehicle", v.id, {"vehicle_number": v.vehicle_number}, user_id, ip)
    db.delete(v)
    db.commit()


def set_flag(db: Session, vehicle_id: int, flag: str, value: bool, reason: str | None, user_id: int,
             ip: str | None) -> Vehicle:
    """Set is_blacklisted / is_stolen; turning a flag ON raises a HIGH alert."""
    v = get_vehicle(db, vehicle_id)
    setattr(v, flag, value)
    label = "blacklisted" if flag == "is_blacklisted" else "reported stolen"
    if value:
        notification_service.notify(db, f"Vehicle {label}",
                                    f"{v.vehicle_number} ({v.owner_name}) {label}." + (f" Reason: {reason}" if reason else ""),
                                    NotificationType.ALERT, Severity.HIGH, link=f"/vehicles/{v.id}")
    action = ("VEHICLE_BLACKLIST" if flag == "is_blacklisted" else "VEHICLE_STOLEN") + ("" if value else "_CLEAR")
    log_action(db, action, "vehicle", v.id, {"value": value, "reason": reason}, user_id, ip)
    db.commit()
    return v


def list_types(db: Session) -> list[VehicleType]:
    return VehicleTypeRepository(db).list_all()


def update_type_toll(db: Session, type_id: int, toll: float, user_id: int, ip: str | None) -> VehicleType:
    vt = VehicleTypeRepository(db).get(type_id)
    if not vt:
        raise NotFoundError("Vehicle type not found")
    old = float(vt.toll_amount)
    vt.toll_amount = Decimal(str(toll))
    log_action(db, "TARIFF_UPDATE", "vehicle_type", vt.id, {"code": vt.code, "old": old, "new": toll}, user_id, ip)
    db.commit()
    return vt
