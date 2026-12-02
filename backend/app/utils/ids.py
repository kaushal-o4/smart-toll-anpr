"""Human-readable business identifiers like TXN20261202-000123 / VIO20261202-000045."""
from __future__ import annotations

import uuid
from datetime import datetime


def temp_code(prefix: str) -> str:
    """Unique placeholder used before the row id is known (replaced right after flush)."""
    return f"{prefix}TMP-{uuid.uuid4().hex[:20]}"


def business_code(prefix: str, row_id: int, when_utc: datetime | None = None) -> str:
    """Build PREFIX + local YYYYMMDD + '-' + zero-padded row id (unique because id is unique)."""
    from app.utils.timeutil import to_local, utcnow
    return f"{prefix}{to_local(when_utc or utcnow()):%Y%m%d}-{row_id:06d}"
