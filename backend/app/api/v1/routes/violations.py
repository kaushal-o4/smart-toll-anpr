"""Violation / fine endpoints."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_admin, require_staff
from app.models import User
from app.schemas.common import Page, PageParams
from app.schemas.transaction import ManualViolationCreate, PayFineRequest, ViolationOut, WaiveRequest
from app.services import fine_service
from app.utils.dates import end_exclusive, start_of

router = APIRouter(prefix="/violations", tags=["Violations"])


@router.get("", response_model=Page[ViolationOut], summary="List violations with filters")
def list_violations(p: PageParams = Depends(page_params), type: str | None = Query(None),
                    status_: str | None = Query(None, alias="status"), severity: str | None = Query(None),
                    vehicle_number: str | None = Query(None), date_from: date | None = Query(None),
                    date_to: date | None = Query(None), db: Session = Depends(get_db),
                    _: User = Depends(require_staff)):
    return fine_service.list_violations(db, **p.model_dump(), type_=type, status=status_, severity=severity,
                                        vehicle_number=vehicle_number, date_from=start_of(date_from),
                                        date_to=end_exclusive(date_to))


@router.get("/{violation_id}", response_model=ViolationOut, summary="Violation details")
def get_violation(violation_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return fine_service.get_violation(db, violation_id)


@router.post("", response_model=ViolationOut, status_code=status.HTTP_201_CREATED, summary="Issue a manual fine")
def create_manual(body: ManualViolationCreate, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require_staff)):
    return fine_service.create_manual(db, body, user.id, client_ip(request))


@router.post("/{violation_id}/pay", response_model=ViolationOut, summary="Record fine payment")
def pay(violation_id: int, body: PayFineRequest, request: Request, db: Session = Depends(get_db),
        user: User = Depends(require_staff)):
    return fine_service.pay(db, violation_id, body.payment_method, user.id, client_ip(request))


@router.post("/{violation_id}/waive", response_model=ViolationOut, summary="Waive a fine (admin)")
def waive(violation_id: int, body: WaiveRequest, request: Request, db: Session = Depends(get_db),
          user: User = Depends(require_admin)):
    return fine_service.waive(db, violation_id, body.reason, user.id, client_ip(request))
