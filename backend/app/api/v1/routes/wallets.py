"""Wallet / FASTag balance endpoints."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_staff
from app.models import User
from app.schemas.common import Page, PageParams
from app.schemas.vehicle import RechargeRequest, RechargeResponse, WalletOut, WalletTxnOut
from app.services import wallet_service

router = APIRouter(prefix="/wallets", tags=["Wallet"])


@router.get("", response_model=Page[WalletOut], summary="FASTag + wallet balances of all vehicles")
def list_wallets(p: PageParams = Depends(page_params), db: Session = Depends(get_db),
                 _: User = Depends(require_staff)):
    return wallet_service.list_wallets(db, **p.model_dump())


@router.get("/{vehicle_id}/history", response_model=Page[WalletTxnOut], summary="Wallet ledger of a vehicle")
def history(vehicle_id: int, p: PageParams = Depends(page_params), db: Session = Depends(get_db),
            _: User = Depends(require_staff)):
    return wallet_service.history(db, vehicle_id, p.page, p.page_size, p.sort_order)


@router.post("/{vehicle_id}/recharge", response_model=RechargeResponse, summary="Recharge wallet or FASTag")
def recharge(vehicle_id: int, body: RechargeRequest, request: Request, db: Session = Depends(get_db),
             user: User = Depends(require_staff)):
    return wallet_service.recharge(db, vehicle_id, body.amount, body.target, body.method, user.id, client_ip(request))
