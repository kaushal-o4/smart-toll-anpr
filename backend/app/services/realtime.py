"""WebSocket broadcast manager for real-time dashboard updates.

Route handlers that touch the DB run in a worker thread (they are sync), but
WebSockets live on the asyncio event loop. `publish()` is therefore
thread-safe: it schedules the broadcast on the loop captured at startup.

Events are queued on the DB session and only published *after a successful
commit* (SQLAlchemy `after_commit` hook) so clients never see data that was
rolled back.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket
from sqlalchemy import event
from sqlalchemy.orm import Session

logger = logging.getLogger("tollvision.ws")


class ConnectionManager:
    """Keeps the set of connected WebSocket clients and fans messages out to them."""

    def __init__(self) -> None:
        self.active: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the server's event loop (called from the app lifespan)."""
        self.loop = loop

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)
        if self.loop is None:
            self.loop = asyncio.get_running_loop()

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        """Send to every client; drop clients whose socket is dead."""
        text = json.dumps(message, default=str)
        for ws in list(self.active):
            try:
                await ws.send_text(text)
            except Exception:  # noqa: BLE001 - client went away
                self.disconnect(ws)

    def publish(self, event_name: str, data: dict[str, Any]) -> None:
        """Thread-safe fire-and-forget broadcast of {event, data}."""
        if not self.active or self.loop is None or self.loop.is_closed():
            return
        msg = {"event": event_name, "data": data}
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(msg), self.loop)
        except RuntimeError:  # loop not running (e.g. shutdown)
            pass


manager = ConnectionManager()


def queue_event(db: Session, event_name: str, obj: Any, schema: Any) -> None:
    """Queue an ORM object to be serialised with `schema` and broadcast after commit."""
    db.info.setdefault("ws_events", []).append((event_name, obj, schema))


@event.listens_for(Session, "after_commit")
def _publish_after_commit(session: Session) -> None:
    """SQLAlchemy hook: publish queued events once the transaction is durable."""
    events = session.info.pop("ws_events", [])
    for name, obj, schema in events:
        try:
            manager.publish(name, schema.model_validate(obj).model_dump(mode="json"))
        except Exception:  # noqa: BLE001 - never break a request because of WS
            logger.debug("ws publish failed", exc_info=True)


@event.listens_for(Session, "after_rollback")
def _drop_after_rollback(session: Session) -> None:
    """Discard queued events if the transaction failed."""
    session.info.pop("ws_events", None)
