"""Fines and violations: overspeed fine formula, manual fines, payment and waiver."""
from __future__ import annotations

import math
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import FineStatus, NotificationType, PaymentMethod, Severity, ViolationType
from app.core.exceptions import BadRequestError, NotFoundError
from app.models import Violation
from app.repositories.base import paginate
from app.repositories.repos import VehicleRepository, ViolationRepository
from app.schemas.transaction import ViolationOut
from app.services import notification_service
from app.services.audit_service import log_action
from app.services.plate_service import normalize_plate
from app.services.realtime import queue_event
from app.services.settings_service import TollRules
from app.utils.ids import business_code, temp_code
from app.utils.timeutil import utcnow


def overspeed_fine(speed: float, rules: TollRules) -> tuple[Decimal, Severity]:
    """Fine = base + per_kmph * (km/h above limit, rounded up), capped. Returns (fine, severity).

    Example (limit 30): 42 km/h -> 500 + 100*12 = Rs 1700, MEDIUM severity.
    """
    excess = speed - rules.speed_limit
    if excess <= 0:
        return Decimal("0.00"), Severity.LOW
    over = math.ceil(round(excess, 2))
    fine = min(rules.base_fine + rules.per_kmph_fine * over, rules.fine_cap)
    severity = Severity.HIGH if over > 20 else Severity.MEDIUM if over > 10 else Severity.LOW
    return Decimal(str(fine)).quantize(Decimal("0.01")), severity


def create_violation(db: Session, *, vehicle_number: str, type_: ViolationType, description: str,
                     fine: Decimal | float = 0, severity: Severity = Severity.LOW, vehicle_id: int | None = None,
                     owner_name: str = "UNKNOWN", camera=None, speed: float | None = None,
                     speed_limit: float | None = None, transaction_id: int | None = None,
                     evidence_path: str | None = None, when: datetime | None = None) -> Violation:
    """Insert a violation row with a VIO... business id and queue a WebSocket push."""
    when = when or utcnow()
    v = Violation(violation_id=temp_code("VIO"), vehicle_id=vehicle_id, vehicle_number=vehicle_number,
                  owner_name=owner_name, type=str(type_), description=description,
                  fine_amount=Decimal(str(fine)), status=FineStatus.UNPAID.value, severity=str(severity),
                  camera_id=camera.id if camera else None, camera=camera, speed_kmph=speed,
                  speed_limit=speed_limit, transaction_id=transaction_id, evidence_image_path=evidence_path,
                  created_at=when)
    ViolationRepository(db).add(v)
    v.violation_id = business_code("VIO", v.id, when)
    queue_event(db, "violation", v, ViolationOut)
    return v


def list_violations(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
                    sort_order: str, type_: str | None, status: str | None, severity: str | None,
                    date_from, date_to, vehicle_number: str | None = None) -> dict:
    """Paginated, filterable violations list."""
    stmt = select(Violation)
    if type_:
        stmt = stmt.where(Violation.type == type_.upper())
    if status:
        stmt = stmt.where(Violation.status == status.upper())
    if severity:
        stmt = stmt.where(Violation.severity == severity.upper())
    if vehicle_number:
        stmt = stmt.where(Violation.vehicle_number == vehicle_number.upper())
    if date_from:
        stmt = stmt.where(Violation.created_at >= date_from)
    if date_to:
        stmt = stmt.where(Violation.created_at < date_to)
    return paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[Violation.vehicle_number, Violation.violation_id, Violation.owner_name,
                                    Violation.description],
                    sort_by=sort_by, sort_order=sort_order, default_sort=Violation.created_at,
                    sortable={"created_at": Violation.created_at, "fine_amount": Violation.fine_amount,
                              "speed_kmph": Violation.speed_kmph, "severity": Violation.severity,
                              "vehicle_number": Violation.vehicle_number, "status": Violation.status})


def get_violation(db: Session, violation_id: int) -> Violation:
    v = ViolationRepository(db).get(violation_id)
    if not v:
        raise NotFoundError("Violation not found")
    return v


def create_manual(db: Session, data, user_id: int, ip: str | None) -> Violation:
    """Operator-issued manual fine (e.g. no helmet, wrong lane)."""
    plate = normalize_plate(data.vehicle_number)
    if not plate.valid:
        raise BadRequestError(f"Invalid vehicle number '{data.vehicle_number}'")
    vehicle = VehicleRepository(db).by_number(plate.normalized)
    camera = None
    if data.camera_id:
        from app.repositories.repos import CameraRepository
        camera = CameraRepository(db).get(data.camera_id)
    v = create_violation(db, vehicle_number=plate.normalized, type_=ViolationType.MANUAL,
                         description=data.description, fine=data.fine_amount, severity=data.severity,
                         vehicle_id=vehicle.id if vehicle else None,
                         owner_name=vehicle.owner_name if vehicle else "UNKNOWN", camera=camera)
    notification_service.notify(db, "Manual fine issued",
                                f"Rs {data.fine_amount:.2f} fine issued to {plate.normalized}: {data.description}",
                                NotificationType.WARNING, data.severity, link=f"/violations/{v.id}")
    log_action(db, "VIOLATION_CREATE", "violation", v.id, {"vehicle": plate.normalized,
                                                         "fine": float(data.fine_amount)}, user_id, ip)
    db.commit()
    return v


def pay(db: Session, violation_id: int, method: PaymentMethod, user_id: int | None, ip: str | None) -> Violation:
    """Mark an UNPAID fine as PAID."""
    v = get_violation(db, violation_id)
    if v.status != FineStatus.UNPAID.value:
        raise BadRequestError(f"Violation is already {v.status}")
    if method == PaymentMethod.PENDING:
        raise BadRequestError("Invalid payment method")
    v.status, v.paid_at = FineStatus.PAID.value, utcnow()
    log_action(db, "VIOLATION_PAY", "violation", v.id, {"method": str(method), "amount": float(v.fine_amount)},
               user_id, ip)
    db.commit()
    return v


def waive(db: Session, violation_id: int, reason: str, user_id: int, ip: str | None) -> Violation:
    """Admin waives a fine (reason is appended to the description for audit)."""
    v = get_violation(db, violation_id)
    if v.status == FineStatus.PAID.value:
        raise BadRequestError("A paid fine cannot be waived")
    v.status = FineStatus.WAIVED.value
    v.description = f"{v.description or ''} [Waived: {reason}]".strip()
    log_action(db, "VIOLATION_WAIVE", "violation", v.id, {"reason": reason}, user_id, ip)
    db.commit()
    return v
