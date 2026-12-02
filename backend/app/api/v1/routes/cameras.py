"""Camera management, heartbeat, snapshot and MJPEG live stream."""
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import ai_or_admin, bearer, client_ip, get_db, require_admin, require_staff, user_from_token
from app.core.config import settings
from app.models import User
from app.schemas.common import Message
from app.schemas.transaction import CameraCreate, CameraOut, CameraUpdate, HeartbeatRequest
from app.services import camera_service
from app.services.settings_service import get_rules

router = APIRouter(prefix="/cameras", tags=["Cameras"])


def stream_auth(db: Session = Depends(get_db), creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                token: str | None = Query(None, description="JWT (for <img> tags that cannot send headers)")) -> None:
    """Video endpoints are used directly in <img src>; auth is optional unless STREAM_REQUIRE_AUTH=true."""
    if settings.STREAM_REQUIRE_AUTH:
        user_from_token(db, creds.credentials if creds else token)


@router.get("", response_model=list[CameraOut], summary="List cameras")
def list_cameras(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return camera_service.list_cameras(db)


@router.get("/{camera_id}", response_model=CameraOut, summary="Camera details")
def get_camera(camera_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return camera_service.get_camera(db, camera_id)


@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED, summary="Add a camera (admin)")
def create_camera(body: CameraCreate, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require_admin)):
    return camera_service.create_camera(db, body, user.id, client_ip(request))


@router.put("/{camera_id}", response_model=CameraOut, summary="Update a camera (admin)")
def update_camera(camera_id: int, body: CameraUpdate, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require_admin)):
    return camera_service.update_camera(db, camera_id, body, user.id, client_ip(request))


@router.delete("/{camera_id}", response_model=Message, summary="Delete a camera (admin)")
def delete_camera(camera_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require_admin)):
    camera_service.delete_camera(db, camera_id, user.id, client_ip(request))
    return {"message": "Camera deleted"}


@router.post("/{camera_id}/heartbeat", response_model=CameraOut,
             summary="Camera/AI heartbeat (X-API-Key or admin JWT)")
def heartbeat(camera_id: int, body: HeartbeatRequest, db: Session = Depends(get_db), _=Depends(ai_or_admin)):
    return camera_service.heartbeat(db, camera_id, body.fps, body.status.value)


@router.get("/{camera_id}/snapshot", response_class=Response, summary="Latest annotated JPEG frame",
            responses={200: {"content": {"image/jpeg": {}}}}, dependencies=[Depends(stream_auth)])
def snapshot(camera_id: int, db: Session = Depends(get_db)):
    cam = camera_service.get_camera(db, camera_id)
    frame = camera_service.snapshot(cam, get_rules(db).speed_limit)
    return Response(frame, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{camera_id}/stream", summary="MJPEG live stream (~5 fps, multipart/x-mixed-replace)",
            response_class=StreamingResponse, dependencies=[Depends(stream_auth)],
            responses={200: {"content": {"multipart/x-mixed-replace; boundary=frame": {}}}})
def stream(camera_id: int, db: Session = Depends(get_db)):
    cam = camera_service.get_camera(db, camera_id)
    limit, code, offline = get_rules(db).speed_limit, cam.code, cam.status != "ONLINE"
    db.close()  # don't hold a DB connection for the whole (endless) stream
    return StreamingResponse(camera_service.mjpeg_stream(code, limit, offline),
                             media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-store"})
