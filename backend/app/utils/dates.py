"""Date helpers for list filters (date_from / date_to query params)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from app.utils.timeutil import local_day_start_utc


def start_of(d: date | None) -> datetime | None:
    """date_from (plaza-local date) -> inclusive UTC bound at local 00:00."""
    return local_day_start_utc(d) if d else None


def end_exclusive(d: date | None) -> datetime | None:
    """date_to filter -> exclusive upper bound (next day 00:00), so the whole day is included."""
    return local_day_start_utc(d + timedelta(days=1)) if d else None
