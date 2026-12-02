"""Runtime settings stored in the `settings` table (editable by admins from the UI)."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import settings as cfg
from app.core.exceptions import BadRequestError
from app.repositories.repos import SettingRepository

# key -> (default value, type) ; only these keys may be written through the API
KNOWN_SETTINGS: dict[str, tuple[str, type]] = {
    "SPEED_LIMIT_KMPH": (str(int(cfg.SPEED_LIMIT_KMPH)), float),
    "GST_PERCENT": (str(int(cfg.GST_PERCENT)), float),
    "PLAZA_NAME": (cfg.PLAZA_NAME, str),
    "OVERSPEED_BASE_FINE": (str(int(cfg.OVERSPEED_BASE_FINE)), float),
    "OVERSPEED_PER_KMPH": (str(int(cfg.OVERSPEED_PER_KMPH)), float),
    "OVERSPEED_FINE_CAP": (str(int(cfg.OVERSPEED_FINE_CAP)), float),
    "LOW_BALANCE_THRESHOLD": ("200", float),
    "CURRENCY": ("INR", str),
}


@dataclass
class TollRules:
    """Typed snapshot of the business rules used by the toll pipeline."""

    speed_limit: float
    gst_percent: float
    plaza_name: str
    base_fine: float
    per_kmph_fine: float
    fine_cap: float
    low_balance: float


def get_all(db: Session) -> dict[str, str]:
    """Return defaults overlaid with DB values as a {key: value} map."""
    data = {k: v[0] for k, v in KNOWN_SETTINGS.items()}
    data.update(SettingRepository(db).as_dict())
    return data


def get_rules(db: Session) -> TollRules:
    """Parse the settings map into a TollRules object (falls back to defaults on bad values)."""
    d = get_all(db)

    def num(key: str) -> float:
        try:
            return float(d[key])
        except (KeyError, ValueError):
            return float(KNOWN_SETTINGS[key][0])

    return TollRules(num("SPEED_LIMIT_KMPH"), num("GST_PERCENT"), d.get("PLAZA_NAME", cfg.PLAZA_NAME),
                     num("OVERSPEED_BASE_FINE"), num("OVERSPEED_PER_KMPH"), num("OVERSPEED_FINE_CAP"),
                     num("LOW_BALANCE_THRESHOLD"))


def update(db: Session, values: dict[str, str]) -> dict[str, str]:
    """Validate and upsert settings; unknown keys or non-numeric numbers are rejected."""
    repo = SettingRepository(db)
    for key, value in values.items():
        key = key.upper()
        if key not in KNOWN_SETTINGS:
            raise BadRequestError(f"Unknown setting '{key}'")
        if KNOWN_SETTINGS[key][1] is float:
            try:
                if float(value) < 0:
                    raise ValueError
            except ValueError:
                raise BadRequestError(f"Setting '{key}' must be a non-negative number") from None
        if len(value) > 255:
            raise BadRequestError(f"Setting '{key}' is too long")
        repo.upsert(key, value)
    return get_all(db)
