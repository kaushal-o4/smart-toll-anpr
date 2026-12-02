"""Schemas for dashboard, analytics, reports, notifications, logs and settings."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator

from app.core.enums import ReportFormat, ReportType
from app.schemas.common import ORMModel


# ---------- dashboard ----------
class DashboardStats(BaseModel):
    today_vehicles: int
    today_revenue: float
    today_transactions: int
    today_violations: int
    overspeed_today: int
    active_cameras: int
    total_cameras: int
    pending_payments: int
    revenue_change_pct: float
    vehicles_change_pct: float


class RevenuePoint(BaseModel):
    date: str
    revenue: float
    transactions: int


class HourlyPoint(BaseModel):
    hour: int
    vehicles: int


class DistributionPoint(BaseModel):
    type: str
    name: str
    count: int


# ---------- analytics ----------
class DateRevenue(BaseModel):
    date: str
    revenue: float


class TypeCount(BaseModel):
    type: str
    count: int


class SpeedBucket(BaseModel):
    bucket: str
    count: int


class TopVehicle(BaseModel):
    vehicle_number: str
    passes: int
    total_paid: float


class AnalyticsOverview(BaseModel):
    revenue_by_day: list[DateRevenue]
    violations_by_type: list[TypeCount]
    speed_distribution: list[SpeedBucket]
    top_vehicles: list[TopVehicle]
    peak_hours: list[HourlyPoint]


class HeatmapCell(BaseModel):
    day: str
    hour: int
    count: int


class RevenuePrediction(BaseModel):
    date: str
    predicted: float
    lower: float
    upper: float


class TrafficPrediction(BaseModel):
    date: str
    predicted_vehicles: int


class Predictions(BaseModel):
    revenue: list[RevenuePrediction]
    traffic: list[TrafficPrediction]
    method: str = "linear-regression+weekday-seasonality"


# ---------- reports ----------
class ReportGenerateRequest(BaseModel):
    report_type: ReportType
    format: ReportFormat
    date_from: date | None = None
    date_to: date | None = None

    @model_validator(mode="after")
    def _range_ok(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to")
        return self


class ReportOut(ORMModel):
    id: int
    name: str
    report_type: str
    format: str
    date_from: date | None = None
    date_to: date | None = None
    generated_by: int | None = None
    created_at: datetime
    download_url: str


class ReportGenerated(BaseModel):
    id: int
    download_url: str


# ---------- notifications / logs / settings ----------
class NotificationOut(ORMModel):
    id: int
    title: str
    message: str
    type: str
    severity: str
    is_read: bool
    user_id: int | None = None
    link: str | None = None
    created_at: datetime


class LogOut(ORMModel):
    id: int
    user_id: int | None = None
    username: str | None = None
    action: str
    entity: str | None = None
    entity_id: str | None = None
    details: str | None = None
    ip_address: str | None = None
    created_at: datetime


class HealthOut(BaseModel):
    status: str
    db: str
    ai_mode: str
    version: str | None = None


SettingsMap = dict[str, str]


class SettingsUpdate(BaseModel):
    """Free-form {key: value}; keys are whitelisted in settings_service."""

    model_config = {"extra": "allow"}

    @model_validator(mode="before")
    @classmethod
    def _stringify(cls, data):
        if not isinstance(data, dict) or not data:
            raise ValueError("Body must be a non-empty object of key: value")
        return {str(k): ("" if v is None else str(v)) for k, v in data.items()}


class PermissionsMatrix(BaseModel):
    roles: list[str]
    permissions: dict[str, list[str]] = Field(..., description="role -> list of permission strings")
    matrix: list[dict]
