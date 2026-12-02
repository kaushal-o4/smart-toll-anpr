"""ORM models package. Importing it registers every table on Base.metadata."""
from app.models.camera import Camera
from app.models.system import AuditLog, Notification, Report, Setting
from app.models.transaction import Transaction, Violation
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleType, Wallet, WalletTransaction

__all__ = ["User", "VehicleType", "Vehicle", "Wallet", "WalletTransaction", "Camera", "Transaction",
           "Violation", "Notification", "AuditLog", "Report", "Setting"]
