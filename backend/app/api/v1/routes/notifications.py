"""Notification endpoints and the real-time WebSocket channel."""
import asyncio

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, page_params, require_staff, user_from_token
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.models import User
from app.schemas.common import CountOut, Message, Page, PageParams
from app.schemas.misc import NotificationOut
from app.services import notification_service
from app.services.realtime import manager

router = APIRouter(prefix="/notifications", tags=["Notifications"])
ws_router = APIRouter(tags=["Notifications"])


@router.get("", response_model=Page[NotificationOut], summary="My notifications (own + broadcast)")
def list_notifications(p: PageParams = Depends(page_params), unread_only: bool = Query(False),
                       db: Session = Depends(get_db), user: User = Depends(require_staff)):
    return notification_service.list_for_user(db, user.id, unread_only, **p.model_dump())


@router.get("/unread-count", response_model=CountOut, summary="Number of unread notifications")
def unread_count(db: Session = Depends(get_db), user: User = Depends(require_staff)):
    return {"count": notification_service.unread_count(db, user.id)}


@router.post("/read-all", response_model=Message, summary="Mark all notifications as read")
def read_all(db: Session = Depends(get_db), user: User = Depends(require_staff)):
    n = notification_service.mark_all_read(db, user.id)
    return {"message": f"{n} notification(s) marked as read"}


@router.post("/{notification_id}/read", response_model=NotificationOut, summary="Mark one notification as read")
def read_one(notification_id: int, db: Session = Depends(get_db), user: User = Depends(require_staff)):
    return notification_service.mark_read(db, notification_id, user.id)


@ws_router.websocket("/ws/notifications")
async def ws_notifications(websocket: WebSocket, token: str = Query("")):
    """Real-time channel. Connect with ?token=<jwt>. Server pushes
    {"event": "notification"|"transaction"|"violation", "data": {...}}.
    Clients may send "ping" and receive {"event": "pong"}."""
    def _auth() -> bool:
        with SessionLocal() as db:
            try:
                user_from_token(db, token)
                return True
            except AppError:
                return False

    if not await asyncio.to_thread(_auth):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await manager.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "data": {"message": "TollVision real-time channel"}})
        while True:
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                await websocket.send_json({"event": "pong", "data": {}})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)
