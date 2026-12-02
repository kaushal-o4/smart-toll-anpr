"""Time handling policy.

* Every timestamp is STORED and RETURNED as naive UTC (ISO 8601, e.g.
  "2026-12-02T13:23:16"); the frontend converts it to the viewer's local time.
  UTC avoids ambiguity when servers / Docker containers run in other zones.
* Business "days" and "hours" (today's revenue, hourly peaks, reports, date
  filters) are computed in the plaza's local zone APP_TIMEZONE
  (default Asia/Kolkata), so "today" means the Indian calendar day.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings

try:
    LOCAL_TZ = ZoneInfo(settings.APP_TIMEZONE)
except Exception:  # noqa: BLE001 - unknown zone / missing tzdata
    LOCAL_TZ = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    """Current time as naive UTC (the storage format)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_now() -> datetime:
    """Current plaza-local time (naive)."""
    return datetime.now(LOCAL_TZ).replace(tzinfo=None)


def to_local(dt_utc: datetime | None) -> datetime | None:
    """Naive UTC -> naive local (for display in PDFs/reports and day/hour bucketing)."""
    if dt_utc is None:
        return None
    return dt_utc.replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ).replace(tzinfo=None)


def local_to_utc(dt_local: datetime) -> datetime:
    """Naive local -> naive UTC (for querying stored timestamps)."""
    return dt_local.replace(tzinfo=LOCAL_TZ).astimezone(timezone.utc).replace(tzinfo=None)


def to_utc_naive(dt: datetime) -> datetime:
    """Any datetime -> naive UTC. Naive input is assumed to be plaza-local (AI module sends local time)."""
    if dt.tzinfo is None:
        return local_to_utc(dt)
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def local_today() -> date:
    return local_now().date()


def local_day_start_utc(d: date) -> datetime:
    """UTC instant at which local calendar day `d` begins."""
    return local_to_utc(datetime(d.year, d.month, d.day))
