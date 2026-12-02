"""String enums shared by models, schemas and services.

Values are the exact strings from CONTRACT.md. They are stored as VARCHAR in
the database (portable across SQLite and MySQL) and validated by Pydantic.
"""
from enum import Enum


class StrEnum(str, Enum):
    """Enum whose members behave like plain strings (JSON-friendly)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)

    @classmethod
    def values(cls) -> list[str]:
        """All allowed raw values (used for DB CHECK constraints)."""
        return [m.value for m in cls]


class Role(StrEnum):
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"


class VehicleTypeCode(StrEnum):
    CAR = "CAR"
    SUV = "SUV"
    TRUCK = "TRUCK"
    BUS = "BUS"
    BIKE = "BIKE"
    AUTO_RICKSHAW = "AUTO_RICKSHAW"
    EMERGENCY = "EMERGENCY"


class TransactionStatus(StrEnum):
    SUCCESS = "SUCCESS"
    PENDING = "PENDING"
    FAILED = "FAILED"


class PaymentMethod(StrEnum):
    FASTAG = "FASTAG"
    WALLET = "WALLET"
    CASH = "CASH"
    UPI = "UPI"
    PENDING = "PENDING"


class ViolationType(StrEnum):
    OVERSPEED = "OVERSPEED"
    DUPLICATE_PLATE = "DUPLICATE_PLATE"
    BLACKLISTED = "BLACKLISTED"
    STOLEN = "STOLEN"
    MANUAL = "MANUAL"


class FineStatus(StrEnum):
    UNPAID = "UNPAID"
    PAID = "PAID"
    WAIVED = "WAIVED"


class CameraStatus(StrEnum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    MAINTENANCE = "MAINTENANCE"


class Severity(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class WalletTxnType(StrEnum):
    RECHARGE = "RECHARGE"
    DEBIT = "DEBIT"
    REFUND = "REFUND"


class NotificationType(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    ALERT = "ALERT"
    SUCCESS = "SUCCESS"


class ReportType(StrEnum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    REVENUE = "REVENUE"
    VIOLATION = "VIOLATION"
    VEHICLE = "VEHICLE"


class ReportFormat(StrEnum):
    PDF = "PDF"
    EXCEL = "EXCEL"
    CSV = "CSV"


# Maps the AI detector's vehicle_class to our tariff VehicleType code.
VEHICLE_CLASS_TO_CODE: dict[str, str] = {
    "car": "CAR",
    "suv": "SUV",
    "truck": "TRUCK",
    "bus": "BUS",
    "motorcycle": "BIKE",
    "bike": "BIKE",
    "auto_rickshaw": "AUTO_RICKSHAW",
    "emergency": "EMERGENCY",
}
CODE_TO_VEHICLE_CLASS: dict[str, str] = {
    "CAR": "car", "SUV": "suv", "TRUCK": "truck", "BUS": "bus",
    "BIKE": "motorcycle", "AUTO_RICKSHAW": "auto_rickshaw", "EMERGENCY": "emergency",
}
