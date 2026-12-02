"""In-app notifications (stored in DB and pushed live over WebSocket)."""
from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.enums import NotificationType, Severity
from app.core.exceptions import NotFoundError
from app.models import Notification
from app.repositories.base import paginate
from app.repositories.repos import NotificationRepository
from app.schemas.misc import NotificationOut
from app.services.realtime import queue_event


def notify(db: Session, title: str, message: str, type_: NotificationType | str = NotificationType.INFO,
           severity: Severity | str = Severity.LOW, user_id: int | None = None,
           link: str | None = None) -> Notification:
    """Create a notification (broadcast when user_id is None) and queue its WebSocket push."""
    n = Notification(title=title[:150], message=message, type=str(type_), severity=str(severity),
                     user_id=user_id, link=link, is_read=False)
    NotificationRepository(db).add(n)
    queue_event(db, "notification", n, NotificationOut)
    return n


def list_for_user(db: Session, user_id: int, unread_only: bool, page: int, page_size: int,
                  search: str | None, sort_by: str | None, sort_order: str) -> dict:
    """Paginated notifications visible to the user (own + broadcast)."""
    stmt = NotificationRepository(db).visible_to(user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    return paginate(db, stmt, page=page, page_size=page_size, search=search,
                    search_columns=[Notification.title, Notification.message], sort_by=sort_by,
                    sort_order=sort_order, default_sort=Notification.created_at,
                    sortable={"created_at": Notification.created_at, "severity": Notification.severity,
                              "type": Notification.type})


def recent_alerts(db: Session, limit: int) -> list[Notification]:
    """Most recent WARNING/ALERT notifications for the dashboard alert panel."""
    stmt = (select(Notification).where(Notification.type.in_(["ALERT", "WARNING"]))
            .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit))
    return list(db.scalars(stmt).all())


def mark_read(db: Session, notification_id: int, user_id: int) -> Notification:
    """Mark one visible notification as read."""
    n = NotificationRepository(db).get(notification_id)
    if not n or (n.user_id is not None and n.user_id != user_id):
        raise NotFoundError("Notification not found")
    n.is_read = True
    db.commit()
    return n


def mark_all_read(db: Session, user_id: int) -> int:
    """Mark every visible unread notification as read; returns how many changed."""
    res = db.execute(update(Notification)
                     .where((Notification.user_id.is_(None)) | (Notification.user_id == user_id),
                            Notification.is_read.is_(False)).values(is_read=True))
    db.commit()
    return res.rowcount or 0


def unread_count(db: Session, user_id: int) -> int:
    return NotificationRepository(db).unread_count(user_id)
