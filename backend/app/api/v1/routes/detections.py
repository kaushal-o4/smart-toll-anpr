"""Detection ingestion: the entry point of the AI -> toll pipeline."""
import asyncio
import base64
import random

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import ai_or_admin, client_ip, get_db, require_staff
from app.core.enums import CODE_TO_VEHICLE_CLASS
from app.core.exceptions import BadRequestError, NotFoundError
from app.models import User
from app.repositories.repos import CameraRepository, VehicleRepository
from app.schemas.transaction import (DetectionEvent, DetectionResult, LiveDetection, SimulateRequest,
                                     SimulateResponse)
from app.services import ai_bridge, camera_service, toll_service
from app.services.plate_service import normalize_plate

router = APIRouter(prefix="/detections", tags=["Detections (AI)"])
MAX_UPLOAD = 8 * 1024 * 1024


def _result(r: toll_service.PipelineResult) -> dict:
    """Shape a PipelineResult as the contract's {transaction, violations, plate_valid, ...}."""
    return {"transaction": r.transaction, "violations": r.violations, "plate_valid": r.plate_valid,
            "normalized_plate": r.normalized_plate, "message": r.message}


@router.post("/event", response_model=DetectionResult, summary="Ingest one detection from the AI module",
             description="Auth: header `X-API-Key: <AI_API_KEY>` or an ADMIN bearer token. Runs the full toll "
                         "pipeline: plate validation, tariff, FASTag/wallet deduction, overspeed fine, "
                         "blacklist/stolen/cloned-plate checks, notifications and audit log.")
def ingest_event(body: DetectionEvent, request: Request, db: Session = Depends(get_db),
                 user: User | None = Depends(ai_or_admin)):
    res = toll_service.process_detection(db, body, user_id=user.id if user else None, ip=client_ip(request),
                                         source="ai" if user is None else "admin")
    return _result(res)


@router.post("/simulate", response_model=SimulateResponse, summary="Generate N synthetic detections (demo)")
def simulate(body: SimulateRequest, request: Request, db: Session = Depends(get_db),
             user: User = Depends(require_staff)):
    cams = [c for c in camera_service.list_cameras(db) if c.status == "ONLINE"] or camera_service.list_cameras(db)
    if body.camera_code:
        cam = CameraRepository(db).get_by(code=body.camera_code.upper())
        if not cam:
            raise NotFoundError(f"Unknown camera '{body.camera_code}'")
        cams = [cam]
    if not cams:
        raise BadRequestError("No cameras configured")
    known = VehicleRepository(db).all_numbers()
    results = []
    for _ in range(body.count):
        cam = random.choice(cams)
        raw = ai_bridge.generate_event(cam.code, known_plates=known)
        # Registered vehicles usually show their real body type; keep ~3% mismatches for cloned-plate demos.
        veh = VehicleRepository(db).by_number(normalize_plate(str(raw.get("vehicle_number_raw", ""))).normalized)
        if veh and random.random() > 0.03:
            raw["vehicle_class"] = CODE_TO_VEHICLE_CLASS.get(veh.vehicle_type.code, raw.get("vehicle_class"))
        raw["camera_code"] = cam.code
        event = DetectionEvent.model_validate(raw)
        res = toll_service.process_detection(db, event, user_id=user.id, ip=client_ip(request), source="simulate",
                                             synthesize_images=True)
        results.append(_result(res))
    return {"count": len(results), "results": results}


@router.post("/upload", response_model=DetectionResult, summary="Run ANPR on an uploaded image")
async def upload(request: Request, file: UploadFile = File(..., description="JPEG/PNG image of a vehicle"),
                 camera_code: str = Form("CAM-01"), db: Session = Depends(get_db),
                 user: User = Depends(require_staff)):
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg", "image/webp"):
        raise BadRequestError("Only JPEG/PNG/WEBP images are accepted")
    data = await file.read()
    if not data or len(data) > MAX_UPLOAD:
        raise BadRequestError("Image is empty or larger than 8 MB")
    events = await asyncio.to_thread(ai_bridge.process_image, data, camera_code.upper())
    raw = dict(events[0])
    raw["camera_code"] = camera_code.upper()
    if not raw.get("vehicle_image_b64"):
        raw["vehicle_image_b64"] = base64.b64encode(data).decode()
    event = DetectionEvent.model_validate(raw)
    res = await asyncio.to_thread(toll_service.process_detection, db, event, user_id=user.id,
                                  ip=client_ip(request), source="upload", synthesize_images=True)
    return _result(res)


@router.get("/live", response_model=list[LiveDetection], summary="Recent detections for the live feed")
def live(limit: int = Query(20, ge=1, le=200), camera_code: str | None = Query(None), db: Session = Depends(get_db),
         _: User = Depends(require_staff)):
    return camera_service.live_feed(db, limit, camera_code)
