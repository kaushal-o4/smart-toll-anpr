"""Transaction queries, receipts (JSON + PDF with QR), manual settlement and e-mail receipts."""
from __future__ import annotations

import base64
import io
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import FineStatus, TransactionStatus
from app.core.exceptions import BadRequestError, NotFoundError
from app.models import Transaction, VehicleType
from app.repositories.base import paginate
from app.repositories.repos import TransactionRepository, VehicleRepository, VehicleTypeRepository, ViolationRepository
from app.schemas.transaction import TransactionOut
from app.services.audit_service import log_action
from app.services.email_service import email_service
from app.services.settings_service import get_rules
from app.services.sms_service import sms_service
from app.utils.timeutil import to_local, utcnow


def list_transactions(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
                      sort_order: str, status: str | None, payment_method: str | None, vehicle_type: str | None,
                      date_from, date_to, vehicle_number: str | None = None) -> dict:
    """Paginated transactions with the filters from CONTRACT.md."""
    stmt = select(Transaction)
    if status:
        stmt = stmt.where(Transaction.status == status.upper())
    if payment_method:
        stmt = stmt.where(Transaction.payment_method == payment_method.upper())
    if vehicle_type:
        stmt = stmt.where(Transaction.vehicle_type_code == vehicle_type.upper())
    if vehicle_number:
        stmt = stmt.where(Transaction.vehicle_number == vehicle_number.upper())
    if date_from:
        stmt = stmt.where(Transaction.created_at >= date_from)
    if date_to:
        stmt = stmt.where(Transaction.created_at < date_to)
    return paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[Transaction.txn_id, Transaction.vehicle_number, Transaction.owner_name],
                    sort_by=sort_by, sort_order=sort_order, default_sort=Transaction.created_at,
                    sortable={"created_at": Transaction.created_at, "total_amount": Transaction.total_amount,
                              "vehicle_number": Transaction.vehicle_number, "status": Transaction.status,
                              "speed_kmph": Transaction.speed_kmph, "txn_id": Transaction.txn_id})


def get_transaction(db: Session, txn_id: int) -> Transaction:
    t = TransactionRepository(db).get(txn_id)
    if not t:
        raise NotFoundError("Transaction not found")
    return t


def qr_png_bytes(data: str) -> bytes:
    """Render a QR code PNG for the receipt."""
    import qrcode
    img = qrcode.make(data, box_size=6, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def receipt(db: Session, txn_id: int) -> dict:
    """Receipt JSON incl. the QR payload and a base64 PNG of the QR code."""
    t = get_transaction(db, txn_id)
    rules = get_rules(db)
    vt: VehicleType | None = VehicleTypeRepository(db).get_by(code=t.vehicle_type_code)
    qr = t.qr_code or f"TOLLVISION|{t.txn_id}"
    return {"plaza_name": rules.plaza_name, "txn_id": t.txn_id,
            "transaction": TransactionOut.model_validate(t).model_dump(),
            "vehicle_type_name": vt.name if vt else t.vehicle_type_code, "gst_percent": rules.gst_percent,
            "qr_code": qr, "qr_code_image": "data:image/png;base64," + base64.b64encode(qr_png_bytes(qr)).decode(),
            "issued_at": utcnow()}


def receipt_pdf(db: Session, txn_id: int) -> tuple[bytes, str]:
    """A5-ish PDF receipt (reportlab) with QR code. Returns (bytes, filename)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A5
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    t = get_transaction(db, txn_id)
    rules = get_rules(db)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A5)
    w, h = A5
    c.setFillColor(colors.HexColor("#0f172a"))
    c.rect(0, h - 28 * mm, w, 28 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(12 * mm, h - 13 * mm, "TollVision - Toll Receipt")
    c.setFont("Helvetica", 9)
    c.drawString(12 * mm, h - 20 * mm, rules.plaza_name)
    c.setFillColor(colors.black)
    rows = [("Transaction ID", t.txn_id), ("Date / Time", f"{to_local(t.created_at):%d-%b-%Y %H:%M:%S} IST"),
            ("Vehicle Number", t.vehicle_number), ("Owner", t.owner_name), ("Vehicle Type", t.vehicle_type_code),
            ("Lane / Camera", f"{t.camera.name} ({t.camera.code})" if t.camera else "-"),
            ("Speed", f"{t.speed_kmph or 0:.1f} km/h"), ("Toll Amount", f"Rs {t.toll_amount:.2f}"),
            (f"GST ({rules.gst_percent:.0f}%)", f"Rs {t.tax_amount:.2f}"), ("Fine", f"Rs {t.fine_amount:.2f}"),
            ("Total", f"Rs {t.total_amount:.2f}"), ("Payment Method", t.payment_method), ("Status", t.status),
            ("Balance After", f"Rs {t.balance_after:.2f}" if t.balance_after is not None else "-")]
    y = h - 40 * mm
    for label, value in rows:
        bold = label in ("Total", "Status")
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10)
        c.drawString(12 * mm, y, label)
        c.drawRightString(w - 12 * mm, y, str(value))
        y -= 7 * mm
    qr = ImageReader(io.BytesIO(qr_png_bytes(t.qr_code or t.txn_id)))
    c.drawImage(qr, (w - 35 * mm) / 2, 14 * mm, 35 * mm, 35 * mm)
    c.setFont("Helvetica-Oblique", 7)
    c.drawCentredString(w / 2, 9 * mm, "Computer generated receipt - barrier-free ANPR tolling. Scan QR to verify.")
    c.showPage()
    c.save()
    return buf.getvalue(), f"receipt_{t.txn_id}.pdf"


def settle(db: Session, txn_id: int, method: str, user_id: int, ip: str | None) -> Transaction:
    """Collect a PENDING transaction manually (cash/UPI) and mark attached fines paid."""
    t = get_transaction(db, txn_id)
    if t.status != TransactionStatus.PENDING.value:
        raise BadRequestError(f"Only PENDING transactions can be settled (current: {t.status})")
    now = utcnow()
    t.status, t.payment_method = TransactionStatus.SUCCESS.value, str(method)
    t.qr_code = (t.qr_code or "").replace("|PENDING|", "|SUCCESS|") or None
    for v in ViolationRepository(db).for_transaction(t.id):
        if v.status == FineStatus.UNPAID.value and v.fine_amount and v.fine_amount > 0:
            v.status, v.paid_at = FineStatus.PAID.value, now
    log_action(db, "TRANSACTION_SETTLE", "transaction", t.txn_id, {"method": str(method),
                                                                 "amount": float(t.total_amount)}, user_id, ip)
    vehicle = VehicleRepository(db).get(t.vehicle_id) if t.vehicle_id else None
    if vehicle:
        sms_service.send(db, vehicle.owner_phone, f"TollVision: Rs {t.total_amount} received via {method} for "
                                                   f"{t.vehicle_number}. Txn {t.txn_id}.")
    db.commit()
    return t


def email_receipt(db: Session, txn_id: int, user_id: int, ip: str | None) -> str:
    """Mock-send the PDF receipt to the owner's e-mail."""
    t = get_transaction(db, txn_id)
    vehicle = VehicleRepository(db).get(t.vehicle_id) if t.vehicle_id else None
    if not vehicle or not vehicle.owner_email:
        raise BadRequestError("No e-mail address on file for this vehicle")
    _, filename = receipt_pdf(db, txn_id)
    email_service.send(db, vehicle.owner_email, f"Toll receipt {t.txn_id}",
                       f"Dear {vehicle.owner_name}, Rs {t.total_amount} charged for {t.vehicle_number}.", filename)
    log_action(db, "RECEIPT_EMAIL", "transaction", t.txn_id, {"to": vehicle.owner_email}, user_id, ip)
    db.commit()
    return f"Receipt e-mailed to {vehicle.owner_email}"
