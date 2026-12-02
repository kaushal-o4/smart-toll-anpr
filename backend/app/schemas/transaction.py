"""Transaction, violation, camera and detection schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.enums import (CameraStatus, PaymentMethod, Severity, VEHICLE_CLASS_TO_CODE)
from app.schemas.common import ORMModel


# ---------- cameras ----------
class CameraBrief(ORMModel):
    id: int
    code: str
    name: str


class CameraOut(CameraBrief):
    location: str | None = None
    lane: str | None = None
    status: str
    fps: int
    resolution: str
    stream_url: str | None = None
    last_heartbeat: datetime | None = None
    created_at: datetime


class CameraCreate(BaseModel):
    code: str = Field(..., pattern=r"^[A-Z0-9-]{3,20}$")
    name: str = Field(..., min_length=2, max_length=80)
    location: str | None = Field(None, max_length=160)
    lane: str | None = Field(None, max_length=20)
    status: CameraStatus = CameraStatus.ONLINE
    fps: int = Field(30, ge=1, le=240)
    resolution: str = Field("1920x1080", pattern=r"^\d{3,5}x\d{3,5}$")
    stream_url: str | None = Field(None, max_length=255)


class CameraUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    location: str | None = Field(None, max_length=160)
    lane: str | None = Field(None, max_length=20)
    status: CameraStatus | None = None
    fps: int | None = Field(None, ge=1, le=240)
    resolution: str | None = Field(None, pattern=r"^\d{3,5}x\d{3,5}$")
    stream_url: str | None = Field(None, max_length=255)


class HeartbeatRequest(BaseModel):
    fps: int | None = Field(None, ge=0, le=240)
    status: CameraStatus = CameraStatus.ONLINE


# ---------- transactions ----------
class TransactionOut(ORMModel):
    id: int
    txn_id: str
    vehicle_number: str
    owner_name: str
    vehicle_type_code: str
    camera: CameraBrief | None = None
    toll_amount: float
    tax_amount: float
    fine_amount: float
    total_amount: float
    payment_method: str
    status: str
    balance_after: float | None = None
    speed_kmph: float | None = None
    confidence: float | None = None
    plate_image_url: str | None = None
    vehicle_image_url: str | None = None
    created_at: datetime


class ReceiptOut(BaseModel):
    plaza_name: str
    txn_id: str
    transaction: TransactionOut
    vehicle_type_name: str
    gst_percent: float
    qr_code: str
    qr_code_image: str = Field(..., description="data:image/png;base64,... QR code")
    issued_at: datetime


class SettleRequest(BaseModel):
    payment_method: PaymentMethod = Field(..., description="CASH or UPI")

    @field_validator("payment_method")
    @classmethod
    def _only_cash_upi(cls, v: PaymentMethod) -> PaymentMethod:
        if v not in (PaymentMethod.CASH, PaymentMethod.UPI):
            raise ValueError("payment_method must be CASH or UPI")
        return v


# ---------- violations ----------
class ViolationOut(ORMModel):
    id: int
    violation_id: str
    vehicle_number: str
    owner_name: str
    type: str
    description: str | None = None
    speed_kmph: float | None = None
    speed_limit: float | None = None
    fine_amount: float
    status: str
    severity: str
    evidence_image_url: str | None = None
    camera: CameraBrief | None = None
    transaction_id: int | None = None
    created_at: datetime
    paid_at: datetime | None = None


class ManualViolationCreate(BaseModel):
    vehicle_number: str = Field(..., min_length=6, max_length=20)
    type: str = Field("MANUAL", pattern="^MANUAL$")
    description: str = Field(..., min_length=3, max_length=500)
    fine_amount: float = Field(..., ge=0, le=100000)
    severity: Severity = Severity.MEDIUM
    camera_id: int | None = None


class PayFineRequest(BaseModel):
    payment_method: PaymentMethod = PaymentMethod.CASH


class WaiveRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)


# ---------- detections ----------
class DetectionEvent(BaseModel):
    """Body the AI module posts for every vehicle it detects (CONTRACT.md)."""

    camera_code: str = Field(..., min_length=2, max_length=20)
    vehicle_number_raw: str = Field(..., min_length=1, max_length=30)
    vehicle_class: str = Field("car", description="car|bus|truck|motorcycle|auto_rickshaw|emergency|suv")
    confidence: float = Field(0.9, ge=0, le=1)
    plate_confidence: float = Field(0.9, ge=0, le=1)
    speed_kmph: float = Field(0, ge=0, le=400)
    timestamp: datetime | None = None
    plate_image_b64: str | None = None
    vehicle_image_b64: str | None = None

    @field_validator("vehicle_class")
    @classmethod
    def _known_class(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in VEHICLE_CLASS_TO_CODE:
            raise ValueError(f"vehicle_class must be one of {sorted(VEHICLE_CLASS_TO_CODE)}")
        return v


class DetectionResult(BaseModel):
    transaction: TransactionOut | None = None
    violations: list[ViolationOut] = []
    plate_valid: bool
    normalized_plate: str
    message: str


class SimulateRequest(BaseModel):
    count: int = Field(1, ge=1, le=20)
    camera_code: str | None = Field(None, max_length=20)


class SimulateResponse(BaseModel):
    count: int
    results: list[DetectionResult]


class LiveDetection(BaseModel):
    """One row in the Live Camera feed."""

    id: str
    timestamp: datetime
    camera_code: str
    vehicle_number: str
    raw_plate: str
    plate_valid: bool
    vehicle_class: str
    vehicle_type_code: str | None = None
    speed_kmph: float | None = None
    confidence: float | None = None
    status: str | None = None
    txn_id: str | None = None
    transaction_id: int | None = None
    total_amount: float | None = None
    violations: list[str] = []
    plate_image_url: str | None = None
    vehicle_image_url: str | None = None
