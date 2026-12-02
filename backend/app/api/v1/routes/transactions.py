"""Toll transaction endpoints: list, details, receipts, settlement."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_staff
from app.models import User
from app.schemas.common import Message, Page, PageParams
from app.schemas.transaction import ReceiptOut, SettleRequest, TransactionOut
from app.services import transaction_service
from app.utils.dates import end_exclusive, start_of

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=Page[TransactionOut], summary="List transactions with filters")
def list_transactions(p: PageParams = Depends(page_params), status: str | None = Query(None),
                      payment_method: str | None = Query(None), vehicle_type: str | None = Query(None),
                      vehicle_number: str | None = Query(None), date_from: date | None = Query(None),
                      date_to: date | None = Query(None), db: Session = Depends(get_db),
                      _: User = Depends(require_staff)):
    return transaction_service.list_transactions(db, **p.model_dump(), status=status, payment_method=payment_method,
                                                 vehicle_type=vehicle_type, vehicle_number=vehicle_number,
                                                 date_from=start_of(date_from), date_to=end_exclusive(date_to))


@router.get("/{txn_id}", response_model=TransactionOut, summary="Transaction details")
def get_transaction(txn_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return transaction_service.get_transaction(db, txn_id)


@router.get("/{txn_id}/receipt", response_model=ReceiptOut, summary="Receipt data incl. QR code")
def receipt(txn_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return transaction_service.receipt(db, txn_id)


@router.get("/{txn_id}/receipt.pdf", response_class=Response, summary="Printable PDF receipt with QR code",
            responses={200: {"content": {"application/pdf": {}}}})
def receipt_pdf(txn_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    pdf, name = transaction_service.receipt_pdf(db, txn_id)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.post("/{txn_id}/settle", response_model=TransactionOut, summary="Settle a PENDING transaction (cash/UPI)")
def settle(txn_id: int, body: SettleRequest, request: Request, db: Session = Depends(get_db),
           user: User = Depends(require_staff)):
    return transaction_service.settle(db, txn_id, body.payment_method.value, user.id, client_ip(request))


@router.post("/{txn_id}/email-receipt", response_model=Message, summary="E-mail the receipt to the owner (mock)")
def email_receipt(txn_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    return {"message": transaction_service.email_receipt(db, txn_id, user.id, client_ip(request))}
