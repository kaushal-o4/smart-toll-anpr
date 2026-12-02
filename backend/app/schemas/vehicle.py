"""Vehicle, vehicle-type and wallet schemas."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel


class VehicleTypeOut(ORMModel):
    id: int
    code: str
    name: str
    toll_amount: float
    is_exempt: bool = False


class VehicleTypeUpdate(BaseModel):
    toll_amount: float = Field(..., ge=0, le=100000)


class VehicleOut(ORMModel):
    id: int
    vehicle_number: str
    owner_name: str
    owner_phone: str | None = None
    owner_email: str | None = None
    vehicle_type: VehicleTypeOut
    model: str | None = None
    manufacturer: str | None = None
    color: str | None = None
    rc_number: str | None = None
    fastag_id: str | None = None
    fastag_balance: float
    wallet_balance: float
    insurance_number: str | None = None
    insurance_expiry: date | None = None
    registration_date: date | None = None
    is_blacklisted: bool
    is_stolen: bool
    created_at: datetime


class VehicleBase(BaseModel):
    owner_name: str | None = Field(None, min_length=2, max_length=120)
    owner_phone: str | None = Field(None, pattern=r"^\+?[0-9 -]{7,20}$")
    owner_email: EmailStr | None = None
    vehicle_type_id: int | None = Field(None, ge=1)
    vehicle_type: str | None = Field(None, description="Alternative to vehicle_type_id: type code e.g. CAR")
    model: str | None = Field(None, max_length=80)
    manufacturer: str | None = Field(None, max_length=80)
    color: str | None = Field(None, max_length=30)
    rc_number: str | None = Field(None, max_length=40)
    fastag_id: str | None = Field(None, max_length=40)
    fastag_balance: float | None = Field(None, ge=0, le=1_000_000)
    insurance_number: str | None = Field(None, max_length=40)
    insurance_expiry: date | None = None
    registration_date: date | None = None
    is_blacklisted: bool | None = None
    is_stolen: bool | None = None

    @field_validator("rc_number", "fastag_id", "insurance_number", "owner_phone", "owner_email",
                     mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        """Empty strings from HTML forms become NULL (keeps UNIQUE columns happy)."""
        return None if isinstance(v, str) and not v.strip() else v


class VehicleCreate(VehicleBase):
    vehicle_number: str = Field(..., min_length=6, max_length=20)
    owner_name: str = Field(..., min_length=2, max_length=120)
    wallet_balance: float = Field(0, ge=0, le=1_000_000)


class VehicleUpdate(VehicleBase):
    vehicle_number: str | None = Field(None, min_length=6, max_length=20)


class BlacklistRequest(BaseModel):
    is_blacklisted: bool
    reason: str | None = Field(None, max_length=255)


class StolenRequest(BaseModel):
    is_stolen: bool
    reason: str | None = Field(None, max_length=255)


class WalletOut(BaseModel):
    vehicle_id: int
    vehicle_number: str
    owner_name: str
    vehicle_type_code: str
    fastag_id: str | None = None
    fastag_balance: float
    wallet_balance: float
    updated_at: datetime | None = None


class WalletTxnOut(ORMModel):
    id: int
    wallet_id: int
    type: str
    amount: float
    balance_after: float
    reference: str | None = None
    created_at: datetime


class RechargeRequest(BaseModel):
    amount: float = Field(..., gt=0, le=100000)
    target: str = Field("WALLET", pattern="^(WALLET|FASTAG)$")
    method: str = Field("UPI", pattern="^(UPI|CASH|CARD)$")


class RechargeResponse(BaseModel):
    wallet_balance: float
    fastag_balance: float
    message: str = "Recharge successful"
