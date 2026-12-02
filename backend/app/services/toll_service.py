"""The heart of the system: turning one AI detection into toll/fine/alerts.

Pipeline for each detection event (process_detection):

 1. Resolve the camera (unknown camera -> 404) and refresh its heartbeat.
 2. Normalise + validate the plate (OCR fixes, Indian regex). Invalid -> stop.
 3. Save evidence images (plate crop / vehicle frame) under /media.
 4. Look up the registered vehicle; map detector class -> tariff type.
 5. Security checks: blacklisted / stolen (HIGH alert), cloned plate
    (same plate at another camera within 10 s, or body type mismatch).
 6. Overspeed check -> fine = 500 + 100/km/h over limit (cap 5000).
 7. Amount = toll + 18% GST + fine.
 8. Payment: FASTag first, then wallet, else PENDING (+ notification, SMS).
    Unregistered vehicles are always PENDING with owner "UNKNOWN".
 9. Persist transaction + violations + notifications + audit log in ONE DB
    transaction (atomic), then push everything over WebSocket.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import settings as cfg
from app.core.enums import (VEHICLE_CLASS_TO_CODE, FineStatus, NotificationType, PaymentMethod, Severity,
                            TransactionStatus, ViolationType)
from app.core.exceptions import NotFoundError
from app.models import Camera, Transaction, Vehicle, VehicleType, Violation
from app.repositories.repos import (CameraRepository, TransactionRepository, VehicleRepository,
                                    VehicleTypeRepository)
from app.schemas.transaction import DetectionEvent, TransactionOut
from app.services import ai_bridge, camera_service, fine_service, notification_service, wallet_service
from app.services.audit_service import log_action
from app.services.plate_service import normalize_plate
from app.services.realtime import queue_event
from app.services.settings_service import TollRules, get_rules
from app.services.sms_service import sms_service
from app.utils.ids import business_code, temp_code
from app.utils.media import save_b64_image, save_bytes
from app.utils.timeutil import utcnow

logger = logging.getLogger("tollvision.toll")
TWO = Decimal("0.01")
# Detector confusion between these body types is normal and not treated as cloning.
COMPATIBLE_TYPES = [{"CAR", "SUV"}]


@dataclass
class PipelineResult:
    """What the pipeline produced for one detection (serialised by the route)."""

    transaction: Transaction | None
    violations: list[Violation] = field(default_factory=list)
    plate_valid: bool = False
    normalized_plate: str = ""
    message: str = ""


def compute_charges(vtype: VehicleType | None, fine: Decimal, rules: TollRules) -> tuple[Decimal, Decimal, Decimal]:
    """Return (toll, gst, total). Exempt classes (bike, emergency) pay no toll."""
    toll = Decimal("0") if (vtype is None or vtype.is_exempt) else Decimal(vtype.toll_amount)
    tax = (toll * Decimal(str(rules.gst_percent)) / Decimal(100)).quantize(TWO)
    total = (toll + tax + fine).quantize(TWO)
    return toll.quantize(TWO), tax, total


def _types_compatible(a: str, b: str) -> bool:
    """True when the detected body type plausibly matches the registered one."""
    return a == b or any(a in g and b in g for g in COMPATIBLE_TYPES)


def build_qr(txn: Transaction) -> str:
    """Compact, verifiable QR payload printed on the receipt."""
    return (f"TOLLVISION|{txn.txn_id}|{txn.vehicle_number}|{Decimal(txn.total_amount):.2f}|"
            f"{txn.status}|{txn.created_at:%Y%m%d%H%M%S}")


def process_detection(db: Session, event: DetectionEvent, *, user_id: int | None = None, ip: str | None = None,
                      source: str = "ai", synthesize_images: bool = False) -> PipelineResult:
    """Run the full toll pipeline for one detection event (see module docstring)."""
    rules = get_rules(db)
    now = utcnow()

    # 1. camera
    camera = CameraRepository(db).get_by(code=event.camera_code.strip().upper())
    if not camera:
        raise NotFoundError(f"Unknown camera '{event.camera_code}'")
    camera.last_heartbeat = now

    # 2. plate
    plate = normalize_plate(event.vehicle_number_raw)
    detected_code = VEHICLE_CLASS_TO_CODE.get(event.vehicle_class, "CAR")
    if not plate.valid:
        notification_service.notify(db, "Unreadable number plate",
                                    f"{camera.code}: OCR read '{event.vehicle_number_raw}' is not a valid Indian plate. "
                                    "Manual review needed.", NotificationType.WARNING, Severity.MEDIUM)
        log_action(db, "DETECTION_INVALID_PLATE", "camera", camera.code,
                   {"raw": event.vehicle_number_raw, "source": source}, user_id, ip)
        db.commit()
        camera_service.record_live(camera.code, event, plate.normalized, False, detected_code, None, [])
        return PipelineResult(None, [], False, plate.normalized,
                              f"Plate '{event.vehicle_number_raw}' is not a valid Indian number plate")
    number = plate.normalized

    # 3. evidence images
    plate_path = save_b64_image(event.plate_image_b64, "plates")
    vehicle_path = save_b64_image(event.vehicle_image_b64, "vehicles")
    if synthesize_images and not plate_path:
        img = ai_bridge.render_plate(number)
        plate_path = save_bytes(img, "plates") if img else None

    # 4. vehicle + tariff
    vehicle: Vehicle | None = VehicleRepository(db).by_number(number)
    if vehicle:
        vtype = vehicle.vehicle_type
    else:
        vtype = VehicleTypeRepository(db).get_by(code=detected_code)
    type_code = vtype.code if vtype else detected_code
    owner = vehicle.owner_name if vehicle else "UNKNOWN"

    txn = Transaction(txn_id=temp_code("TXN"), vehicle_id=vehicle.id if vehicle else None, vehicle_number=number,
                      owner_name=owner, vehicle_type_code=type_code, camera_id=camera.id, camera=camera,
                      speed_kmph=round(event.speed_kmph, 1), confidence=round(event.plate_confidence, 3),
                      plate_image_path=plate_path, vehicle_image_path=vehicle_path, created_at=now)
    TransactionRepository(db).add(txn)  # flush -> txn.id available for linking
    txn.txn_id = business_code("TXN", txn.id, now)
    evidence = vehicle_path or plate_path
    violations: list[Violation] = []
    notes: list[str] = []

    def add_violation(type_, desc, fine=Decimal("0"), sev=Severity.LOW, speed=None, limit=None) -> Violation:
        v = fine_service.create_violation(db, vehicle_number=number, type_=type_, description=desc, fine=fine,
                                          severity=sev, vehicle_id=vehicle.id if vehicle else None,
                                          owner_name=owner, camera=camera, speed=speed, speed_limit=limit,
                                          transaction_id=txn.id, evidence_path=evidence, when=now)
        violations.append(v)
        return v

    # 5. security checks
    if vehicle and (vehicle.is_blacklisted or vehicle.is_stolen):
        vt = ViolationType.STOLEN if vehicle.is_stolen else ViolationType.BLACKLISTED
        label = "STOLEN" if vehicle.is_stolen else "BLACKLISTED"
        add_violation(vt, f"{label} vehicle {number} detected at {camera.name} ({camera.code})", sev=Severity.HIGH)
        notification_service.notify(db, f"{label} vehicle detected!",
                                    f"{number} ({owner}) passed {camera.name} at {now:%H:%M:%S}. Alert authorities.",
                                    NotificationType.ALERT, Severity.HIGH, link=f"/vehicles/{vehicle.id}")
        notes.append(f"{label.lower()} alert raised")

    since = now - timedelta(seconds=cfg.DUPLICATE_WINDOW_SECONDS)
    other = TransactionRepository(db).recent_at_other_camera(number, camera.id, since)
    if other is not None and other.id != txn.id:
        other_cam = other.camera.code if other.camera else "another lane"
        add_violation(ViolationType.DUPLICATE_PLATE,
                      f"Plate {number} seen at {other_cam} and {camera.code} within "
                      f"{cfg.DUPLICATE_WINDOW_SECONDS}s - possible cloned plate", sev=Severity.HIGH)
        notification_service.notify(db, "Possible cloned number plate",
                                    f"{number} detected at two lanes ({other_cam}, {camera.code}) within "
                                    f"{cfg.DUPLICATE_WINDOW_SECONDS} seconds.", NotificationType.ALERT, Severity.HIGH)
        notes.append("duplicate plate")
    elif vehicle and event.confidence >= 0.6 and not _types_compatible(detected_code, vehicle.vehicle_type.code):
        add_violation(ViolationType.DUPLICATE_PLATE,
                      f"Detected body type {detected_code} does not match registered type "
                      f"{vehicle.vehicle_type.code} - possible cloned plate", sev=Severity.MEDIUM)
        notification_service.notify(db, "Vehicle type mismatch",
                                    f"{number} registered as {vehicle.vehicle_type.code} but camera saw {detected_code}.",
                                    NotificationType.WARNING, Severity.MEDIUM)
        notes.append("type mismatch")

    # 6. overspeed (emergency vehicles on duty are exempt)
    fine_total = Decimal("0")
    overspeed_v: Violation | None = None
    if event.speed_kmph > rules.speed_limit and type_code != "EMERGENCY":
        fine, sev = fine_service.overspeed_fine(event.speed_kmph, rules)
        overspeed_v = add_violation(ViolationType.OVERSPEED,
                                    f"Overspeeding: {event.speed_kmph:.1f} km/h in a {rules.speed_limit:.0f} km/h zone",
                                    fine, sev, speed=round(event.speed_kmph, 1), limit=rules.speed_limit)
        fine_total = fine
        notification_service.notify(db, "Overspeed violation",
                                    f"{number} at {event.speed_kmph:.1f} km/h (limit {rules.speed_limit:.0f}). "
                                    f"Fine Rs {fine}.", NotificationType.WARNING, sev, link=f"/violations/{overspeed_v.id}")
        sms_service.send(db, vehicle.owner_phone if vehicle else None,
                         f"TollVision: Overspeed {event.speed_kmph:.0f} km/h detected for {number}. Fine Rs {fine}.")
        notes.append(f"overspeed fine Rs {fine}")

    # 7. charges
    toll, tax, total = compute_charges(vtype, fine_total, rules)
    txn.toll_amount, txn.tax_amount, txn.fine_amount, txn.total_amount = toll, tax, fine_total, total

    # 8. payment
    if vehicle is None:
        if total == 0:
            txn.status, txn.payment_method = TransactionStatus.SUCCESS.value, PaymentMethod.CASH.value
        else:
            txn.status, txn.payment_method = TransactionStatus.PENDING.value, PaymentMethod.PENDING.value
            notification_service.notify(db, "Unregistered vehicle",
                                        f"{number} ({type_code}) is not registered. Rs {total} pending collection.",
                                        NotificationType.WARNING, Severity.MEDIUM, link=f"/transactions/{txn.id}")
            notes.append("unregistered vehicle - payment pending")
    else:
        wallet = wallet_service.ensure_wallet(db, vehicle)
        fastag = Decimal(vehicle.fastag_balance or 0)
        if total == 0:
            txn.status, txn.payment_method, txn.balance_after = "SUCCESS", "FASTAG", fastag
        elif fastag >= total:
            vehicle.fastag_balance = (fastag - total).quantize(TWO)
            txn.status, txn.payment_method = TransactionStatus.SUCCESS.value, PaymentMethod.FASTAG.value
            txn.balance_after = vehicle.fastag_balance
            if vehicle.fastag_balance < Decimal(str(rules.low_balance)):
                notification_service.notify(db, "Low FASTag balance",
                                            f"{number} FASTag balance is Rs {vehicle.fastag_balance}. Recharge soon.",
                                            NotificationType.INFO, Severity.LOW, link=f"/wallet?vehicle={vehicle.id}")
        elif Decimal(wallet.balance or 0) >= total:
            wallet_service.debit_wallet(db, wallet, total, f"Toll {txn.txn_id}")
            txn.status, txn.payment_method = TransactionStatus.SUCCESS.value, PaymentMethod.WALLET.value
            txn.balance_after = wallet.balance
            notes.append("paid from wallet")
        else:
            txn.status, txn.payment_method = TransactionStatus.PENDING.value, PaymentMethod.PENDING.value
            txn.balance_after = fastag
            notification_service.notify(db, "Insufficient balance",
                                        f"{number}: FASTag Rs {fastag} and wallet Rs {wallet.balance} are below "
                                        f"Rs {total}. Payment pending.", NotificationType.WARNING, Severity.MEDIUM,
                                        link=f"/transactions/{txn.id}")
            notes.append("insufficient balance - payment pending")
        if txn.status == TransactionStatus.SUCCESS.value and total > 0:
            sms_service.send(db, vehicle.owner_phone,
                             f"TollVision: Rs {total} deducted via {txn.payment_method} for {number} at "
                             f"{rules.plaza_name}. Txn {txn.txn_id}. Bal Rs {txn.balance_after}.")
    if overspeed_v is not None and txn.status == TransactionStatus.SUCCESS.value:
        overspeed_v.status, overspeed_v.paid_at = FineStatus.PAID.value, now

    txn.qr_code = build_qr(txn)
    queue_event(db, "transaction", txn, TransactionOut)
    log_action(db, "DETECTION_PROCESSED", "transaction", txn.txn_id,
               {"plate": number, "camera": camera.code, "status": txn.status, "total": float(total),
                "violations": [v.type for v in violations], "source": source}, user_id, ip)

    # 9. one atomic commit (WebSocket events are published by the after_commit hook)
    db.commit()
    camera_service.record_live(camera.code, event, number, True, type_code, txn, violations)
    msg = f"{number}: {txn.status} Rs {total}" + (f" ({'; '.join(notes)})" if notes else "")
    logger.info("Pipeline %s", msg)
    return PipelineResult(txn, violations, True, number, msg)
