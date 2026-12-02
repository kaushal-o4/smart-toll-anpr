"""Audit logging: every mutating action writes a row to the `logs` table.

This gives accountability ("who blacklisted this vehicle and when?") and is
shown on the admin Logs page.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, User
from app.repositories.base import paginate

logger = logging.getLogger("tollvision.audit")


def log_action(db: Session, action: str, entity: str | None = None, entity_id: Any = None,
               details: Any = None, user_id: int | None = None, ip: str | None = None) -> AuditLog:
    """Add an audit row (committed together with the caller's transaction)."""
    if details is not None and not isinstance(details, str):
        details = json.dumps(details, default=str)
    row = AuditLog(action=action[:60], entity=entity, entity_id=None if entity_id is None else str(entity_id),
                   details=details, user_id=user_id, ip_address=ip)
    db.add(row)
    logger.info("AUDIT %s %s#%s by user=%s ip=%s", action, entity, entity_id, user_id, ip)
    return row


def list_logs(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
              sort_order: str, action: str | None, user_id: int | None, date_from, date_to) -> dict:
    """Paginated, filterable audit log; adds `username` to each item for display."""
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action.upper())
    if user_id:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    if date_to:
        stmt = stmt.where(AuditLog.created_at < date_to)
    page_data = paginate(db, stmt, page=page, page_size=page_size, search=search,
                         search_columns=[AuditLog.action, AuditLog.entity, AuditLog.details, AuditLog.ip_address],
                         sort_by=sort_by, sort_order=sort_order, default_sort=AuditLog.id,
                         sortable={"created_at": AuditLog.created_at, "action": AuditLog.action, "id": AuditLog.id})
    ids = {r.user_id for r in page_data["items"] if r.user_id}
    names = dict(db.execute(select(User.id, User.username).where(User.id.in_(ids))).all()) if ids else {}
    page_data["items"] = [{**{c: getattr(r, c) for c in ("id", "user_id", "action", "entity", "entity_id",
                                                         "details", "ip_address", "created_at")},
                           "username": names.get(r.user_id)} for r in page_data["items"]]
    return page_data
