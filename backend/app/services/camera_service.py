"""Cameras: CRUD, heartbeat, live detection feed and MJPEG frame streaming."""
from __future__ import annotations

import asyncio
import threading
import uuid
from collections import deque
from datetime import datetime, timedelta
from typing import Any, AsyncIterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import CameraStatus, NotificationType, Severity
from app.core.exceptions import ConflictError, NotFoundError
from app.models import Camera, Transaction
from app.repositories.repos import CameraRepository, TransactionRepository
from app.services import ai_bridge, notification_service
from app.services.audit_service import log_action
from app.utils.media import media_url
from app.utils.timeutil import utcnow

# Recent detections (in memory, newest first) for the Live Camera page.
_live: deque[dict[str, Any]] = deque(maxlen=200)
_live_lock = threading.Lock()
# Last frame per camera for /snapshot.
_last_frame: dict[str, bytes] = {}
STREAM_FPS = 5


def record_live(camera_code: str, event, plate: str, valid: bool, type_code: str | None,
                txn: Transaction | None, violations: list) -> None:
    """Store a processed detection in the in-memory live feed."""
    item = {
        "id": uuid.uuid4().hex[:12], "timestamp": utcnow(), "camera_code": camera_code,
        "vehicle_number": plate or event.vehicle_number_raw, "raw_plate": event.vehicle_number_raw,
        "plate_valid": valid, "vehicle_class": event.vehicle_class, "vehicle_type_code": type_code,
        "speed_kmph": round(event.speed_kmph, 1), "confidence": event.plate_confidence,
        "status": txn.status if txn else "INVALID_PLATE", "txn_id": txn.txn_id if txn else None,
        "transaction_id": txn.id if txn else None, "total_amount": float(txn.total_amount) if txn else None,
        "violations": [v.type for v in violations],
        "plate_image_url": txn.plate_image_url if txn else None,
        "vehicle_image_url": txn.vehicle_image_url if txn else None,
    }
    with _live_lock:
        _live.appendleft(item)


def live_feed(db: Session, limit: int, camera_code: str | None = None) -> list[dict]:
    """Recent detections; after a restart (empty memory) fall back to recent DB transactions."""
    with _live_lock:
        items = [i for i in _live if not camera_code or i["camera_code"] == camera_code.upper()][:limit]
    if items:
        return items
    out = []
    for t in TransactionRepository(db).recent(limit):
        out.append({"id": f"txn-{t.id}", "timestamp": t.created_at,
                    "camera_code": t.camera.code if t.camera else "-", "vehicle_number": t.vehicle_number,
                    "raw_plate": t.vehicle_number, "plate_valid": True, "vehicle_class": t.vehicle_type_code.lower(),
                    "vehicle_type_code": t.vehicle_type_code, "speed_kmph": t.speed_kmph, "confidence": t.confidence,
                    "status": t.status, "txn_id": t.txn_id, "transaction_id": t.id,
                    "total_amount": float(t.total_amount), "violations": [],
                    "plate_image_url": media_url(t.plate_image_path),
                    "vehicle_image_url": media_url(t.vehicle_image_path)})
    return out


def _recent_detections_for(camera_code: str) -> list[dict]:
    """Detections from the last few seconds, drawn on the camera frame."""
    cutoff = utcnow() - timedelta(seconds=8)
    with _live_lock:
        recent = [i for i in _live if i["camera_code"] == camera_code and i["timestamp"] >= cutoff][:3]
    return [{"vehicle_class": i["vehicle_class"], "vehicle_number_raw": i["vehicle_number"],
             "speed_kmph": i["speed_kmph"], "confidence": i["confidence"] or 0.9} for i in recent]


# ---------------------------------------------------------------- CRUD
def get_camera(db: Session, camera_id: int) -> Camera:
    cam = CameraRepository(db).get(camera_id)
    if not cam:
        raise NotFoundError("Camera not found")
    return cam


def list_cameras(db: Session) -> list[Camera]:
    return list(db.scalars(select(Camera).order_by(Camera.code)).all())


def create_camera(db: Session, data, user_id: int, ip: str | None) -> Camera:
    """Register a new camera (code must be unique)."""
    if CameraRepository(db).get_by(code=data.code):
        raise ConflictError(f"Camera code {data.code} already exists")
    cam = Camera(**{**data.model_dump(), "status": str(data.status)})
    CameraRepository(db).add(cam)
    log_action(db, "CAMERA_CREATE", "camera", cam.id, {"code": cam.code}, user_id, ip)
    db.commit()
    return cam


def update_camera(db: Session, camera_id: int, data, user_id: int, ip: str | None) -> Camera:
    """Partial update; status changes to OFFLINE raise a warning notification."""
    cam = get_camera(db, camera_id)
    changes = data.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(cam, k, str(v) if k == "status" and v is not None else v)
    if changes.get("status") in (CameraStatus.OFFLINE, CameraStatus.MAINTENANCE):
        notification_service.notify(db, f"Camera {cam.code} {cam.status}", f"{cam.name} is now {cam.status}.",
                                    NotificationType.WARNING, Severity.MEDIUM, link="/live")
    log_action(db, "CAMERA_UPDATE", "camera", cam.id, changes, user_id, ip)
    db.commit()
    return cam


def delete_camera(db: Session, camera_id: int, user_id: int, ip: str | None) -> None:
    cam = get_camera(db, camera_id)
    log_action(db, "CAMERA_DELETE", "camera", cam.id, {"code": cam.code}, user_id, ip)
    CameraRepository(db).delete(cam)
    db.commit()


def heartbeat(db: Session, camera_id: int, fps: int | None, status: str) -> Camera:
    """AI module pings this periodically so the dashboard can show camera health."""
    cam = get_camera(db, camera_id)
    cam.last_heartbeat = utcnow()
    cam.status = str(status)
    if fps:
        cam.fps = fps
    db.commit()
    return cam


# ---------------------------------------------------------------- frames
def snapshot(camera: Camera, speed_limit: float) -> bytes:
    """Latest frame of this camera (renders a fresh synthetic one)."""
    frame = ai_bridge.render_frame(camera.code, _recent_detections_for(camera.code) or None, speed_limit)
    _last_frame[camera.code] = frame
    return frame


async def mjpeg_stream(camera_code: str, speed_limit: float, offline: bool) -> AsyncIterator[bytes]:
    """Yield multipart MJPEG chunks at ~5 fps; rendering runs in a worker thread."""
    boundary = b"--frame\r\n"
    while True:
        if offline:
            frame = await asyncio.to_thread(ai_bridge.render_frame, f"{camera_code} (OFFLINE)", [], speed_limit)
        else:
            dets = _recent_detections_for(camera_code) or None
            frame = await asyncio.to_thread(ai_bridge.render_frame, camera_code, dets, speed_limit)
        _last_frame[camera_code] = frame
        yield (boundary + b"Content-Type: image/jpeg\r\nContent-Length: " + str(len(frame)).encode()
               + b"\r\n\r\n" + frame + b"\r\n")
        await asyncio.sleep(1 / STREAM_FPS)
