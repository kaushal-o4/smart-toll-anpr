"""End-to-end ANPR pipeline: frame in -> annotated frame + toll events out.

Per video frame (``mode == "yolov8"``)::

    frame --YOLOv8--> vehicle boxes --tracker--> stable track IDs
          --speed estimator (two virtual lines)--> km/h per track
          --when a track crosses its 2nd line (exactly once per track):
                crop vehicle -> plate detector -> plate crop -> EasyOCR
                -> validator (cleanup/OCR fixes) -> classifier
                -> build event dict (same shape as POST /detections/event)
          --annotator--> annotated frame for display / MJPEG stream

``mode == "simulation"`` (heavy libs unavailable): events come from
:class:`~ai_module.simulator.TrafficSimulator` and frames are synthetic.

Event dict keys (exactly the backend body)::

    camera_code, vehicle_number_raw, vehicle_class, confidence,
    plate_confidence, speed_kmph, timestamp (ISO), plate_image_b64, vehicle_image_b64
"""

from __future__ import annotations

import base64
import importlib.util
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .config import AIConfig
from .plate_validator import normalize_plate, validate_plate

log = logging.getLogger(__name__)

EVENT_KEYS = (
    "camera_code",
    "vehicle_number_raw",
    "vehicle_class",
    "confidence",
    "plate_confidence",
    "speed_kmph",
    "timestamp",
    "plate_image_b64",
    "vehicle_image_b64",
)


def heavy_deps_available() -> bool:
    """True if ultralytics, easyocr and cv2 can all be imported."""
    for mod in ("cv2", "ultralytics", "easyocr"):
        if importlib.util.find_spec(mod) is None:
            return False
    try:
        import cv2  # noqa: F401
        import easyocr  # noqa: F401
        import ultralytics  # noqa: F401
    except Exception as exc:  # broken install (e.g. torch DLL error)
        log.info("Heavy AI deps present but failed to import: %s", exc)
        return False
    return True


def _to_iso(ts) -> str:
    """Accept datetime / epoch float / ISO string / None and return an ISO-8601 string."""
    if ts is None:
        return datetime.now().isoformat(timespec="seconds")
    if isinstance(ts, datetime):
        return ts.isoformat(timespec="seconds")
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts).isoformat(timespec="seconds")
    return str(ts)


def _to_epoch(ts) -> float:
    """Convert a timestamp in any accepted form to epoch seconds (for speed maths)."""
    if ts is None:
        return time.time()
    if isinstance(ts, datetime):
        return ts.timestamp()
    if isinstance(ts, (int, float)):
        return float(ts)
    return datetime.fromisoformat(str(ts)).timestamp()


def encode_jpeg_b64(img, quality: int = 80) -> Optional[str]:
    """BGR numpy image -> base64 JPEG string (None if empty / cv2 missing)."""
    if img is None or getattr(img, "size", 0) == 0:
        return None
    try:
        import cv2
    except ImportError:
        return None
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    return base64.b64encode(buf.tobytes()).decode("ascii") if ok else None


class ANPRPipeline:
    """Orchestrates detection, tracking, speed, plate reading and event creation.

    :param mode: ``"auto"`` (default: yolov8 if deps import, else simulation),
                 ``"yolov8"`` (force real CV; raises if deps missing) or ``"simulation"``.
    """

    def __init__(self, mode: str = "auto", config: Optional[AIConfig] = None, seed: Optional[int] = None):
        self.config = config or AIConfig()
        if mode not in ("auto", "yolov8", "simulation"):
            raise ValueError("mode must be 'auto', 'yolov8' or 'simulation'")
        if mode == "auto":
            mode = "yolov8" if heavy_deps_available() else "simulation"
        elif mode == "yolov8" and not heavy_deps_available():
            raise RuntimeError("yolov8 mode requires ultralytics, easyocr and opencv-python")
        self.mode = mode

        from .simulator import TrafficSimulator

        self.simulator = TrafficSimulator(seed=seed)
        self.detector = self.plate_detector = self.plate_reader = None
        if self.mode == "yolov8":
            from .detector import VehicleDetector
            from .plate_detector import PlateDetector
            from .plate_reader import PlateReader

            self.detector = VehicleDetector(self.config)
            self.plate_detector = PlateDetector(self.config)
            self.plate_reader = PlateReader(self.config)

        from .classifier import VehicleClassifier
        from .tracker import CentroidTracker

        self.classifier = VehicleClassifier(self.config)
        self.tracker = CentroidTracker(self.config.tracker_max_distance, self.config.tracker_iou_threshold, self.config.tracker_max_missed)
        self.speed = None  # created on first frame (needs frame height)
        self._frame_h: Optional[int] = None
        self.vehicle_count = 0
        self._last_t: Optional[float] = None
        self.fps: Optional[float] = None
        log.info("ANPRPipeline running in %s mode", self.mode)

    # ------------------------------------------------------------------ helpers
    def _ensure_speed(self, frame_h: int) -> None:
        from .speed_estimator import SpeedEstimator

        if self.speed is None or self._frame_h != frame_h:
            y1, y2 = self.config.line_pixels(frame_h)
            self.speed = SpeedEstimator(y1, y2, self.config.line_distance_m, self.config.ppm(frame_h))
            self._frame_h = frame_h

    @staticmethod
    def _crop(frame, bbox, pad: int = 0):
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = (int(v) for v in bbox)
        return frame[max(0, y1 - pad) : min(h, y2 + pad), max(0, x1 - pad) : min(w, x2 + pad)]

    def read_plate(self, vehicle_crop) -> Tuple[str, float, Optional[object]]:
        """Locate + OCR the plate in a vehicle crop. Returns ``(raw_text, ocr_conf, plate_crop)``."""
        if self.plate_detector is None or self.plate_reader is None:
            return "", 0.0, None
        found = self.plate_detector.detect(vehicle_crop)
        plate_crop = None
        if found:
            (px1, py1, px2, py2), _ = found
            plate_crop = vehicle_crop[py1:py2, px1:px2]
        # if localisation failed, OCR the lower half of the vehicle (plates live there)
        target = plate_crop if plate_crop is not None and plate_crop.size else vehicle_crop[vehicle_crop.shape[0] // 2 :]
        text, conf = self.plate_reader.read(target)
        return text, conf, (plate_crop if plate_crop is not None and plate_crop.size else None)

    def _build_event(self, camera_code: str, raw_plate: str, vclass: str, conf: float, plate_conf: float, speed, timestamp, plate_img=None, vehicle_img=None) -> Dict:
        """Assemble an event dict with exactly the contract keys."""
        return {
            "camera_code": camera_code,
            "vehicle_number_raw": raw_plate,
            "vehicle_class": vclass,
            "confidence": round(float(conf), 4),
            "plate_confidence": round(float(plate_conf), 4),
            "speed_kmph": None if speed is None else round(float(speed), 2),
            "timestamp": _to_iso(timestamp),
            "plate_image_b64": encode_jpeg_b64(plate_img, self.config.jpeg_quality),
            "vehicle_image_b64": encode_jpeg_b64(vehicle_img, self.config.jpeg_quality),
        }

    # ------------------------------------------------------------------ video
    def process_frame(self, frame, camera_code: str, timestamp=None) -> Tuple[object, List[Dict]]:
        """Process one BGR video frame.

        :returns: ``(annotated_frame, events)`` - ``events`` contains one event
                  per vehicle, emitted on the frame where it crosses its second
                  virtual line (so speed is known). In simulation mode the
                  input frame is replaced by a synthetic frame (BGR array, or JPEG
                  bytes if OpenCV is missing) and no events
                  are produced here (use :meth:`simulate_event`).
        """
        t = _to_epoch(timestamp)
        if self._last_t is not None and t > self._last_t:
            inst = 1.0 / (t - self._last_t)
            self.fps = inst if self.fps is None else 0.9 * self.fps + 0.1 * inst
        self._last_t = t

        if self.mode == "simulation":
            jpeg = self.simulator.render_frame(camera_code, speed_limit=self.config.speed_limit_kmph, line1_frac=self.config.line1_y, line2_frac=self.config.line2_y, now=t)
            try:
                import cv2
                import numpy as np

                return cv2.imdecode(np.frombuffer(jpeg, dtype="uint8"), cv2.IMREAD_COLOR), []
            except ImportError:
                return jpeg, []

        from .annotator import annotate

        h = frame.shape[0]
        self._ensure_speed(h)
        detections = self.detector.detect(frame)  # type: ignore[union-attr]
        tracks = self.tracker.update(detections, t)
        events: List[Dict] = []
        overlay: List[Dict] = []
        for tr in tracks:
            if "first_seen" not in tr.data:
                tr.data["first_seen"] = t
                self.vehicle_count += 1
            self.speed.update(tr.track_id, tr.centroid[1], t)  # type: ignore[union-attr]
            final_speed = self.speed.get_speed(tr.track_id)  # type: ignore[union-attr]
            shown_speed = final_speed if final_speed is not None else self.speed.current_speed(tr.track_id)  # type: ignore[union-attr]
            crop = self._crop(frame, tr.bbox)
            vclass = tr.data.get("class") or self.classifier.classify(tr.class_name, tr.bbox, frame.shape, crop)
            # Try reading the plate while the vehicle is big/close (a few times), keep the best read.
            if not tr.data.get("event_sent") and crop.size and tr.data.get("ocr_tries", 0) < 5 and tr.hits % 3 == 0:
                tr.data["ocr_tries"] = tr.data.get("ocr_tries", 0) + 1
                text, conf, pcrop = self.read_plate(self._crop(frame, tr.bbox, pad=4))
                if text and conf >= tr.data.get("plate_conf", 0.0):
                    valid = validate_plate(text)["is_valid"]
                    if valid or not tr.data.get("plate_valid"):
                        tr.data.update(plate=text, plate_conf=conf, plate_img=pcrop, vehicle_img=crop.copy(), plate_valid=valid)
            if final_speed is not None and not tr.data.get("event_sent"):
                tr.data["event_sent"] = True
                if not tr.data.get("plate"):  # one last OCR attempt
                    text, conf, pcrop = self.read_plate(self._crop(frame, tr.bbox, pad=4))
                    tr.data.update(plate=text, plate_conf=conf, plate_img=pcrop, vehicle_img=crop.copy())
                tr.data["class"] = vclass
                if tr.data.get("plate") and tr.data.get("plate_conf", 0) >= self.config.ocr_conf_threshold * 0.5:
                    events.append(self._build_event(camera_code, tr.data["plate"], vclass, tr.confidence, tr.data.get("plate_conf", 0.0), final_speed, timestamp if timestamp is not None else t, tr.data.get("plate_img"), tr.data.get("vehicle_img")))
                else:
                    log.info("Track %s crossed at %.1f km/h but plate unreadable - no event", tr.track_id, final_speed)
            overlay.append({"track_id": tr.track_id, "bbox": tr.bbox, "class_name": vclass, "confidence": tr.confidence, "plate": normalize_plate(tr.data.get("plate")) if tr.data.get("plate") else None, "speed": shown_speed})
        for tid in list(self.speed.states):  # free speed state of tracks the tracker dropped
            if tid not in self.tracker.tracks:
                self.speed.remove(tid)
        y1, y2 = self.config.line_pixels(h)
        annotated = annotate(frame, overlay, y1, y2, self.config.speed_limit_kmph, self.fps, self.vehicle_count, camera_code, datetime.fromtimestamp(t))
        return annotated, events

    # ------------------------------------------------------------------ still
    def process_image(self, image_bytes: bytes, camera_code: str, timestamp=None) -> List[Dict]:
        """Run ANPR on one still image (JPEG/PNG bytes) -> list of events.

        A still image has no motion, so speed cannot be measured: ``speed_kmph``
        is 0.0 in yolov8 mode. In simulation mode one realistic simulated event
        (with simulated speed) is returned.
        """
        if self.mode == "simulation":
            return [self.simulator.generate_event(camera_code, timestamp=timestamp if isinstance(timestamp, datetime) else None)]
        import cv2
        import numpy as np

        frame = cv2.imdecode(np.frombuffer(image_bytes, dtype="uint8"), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("could not decode image")
        events: List[Dict] = []
        detections = self.detector.detect(frame)  # type: ignore[union-attr]
        if not detections:  # maybe a close-up plate photo: OCR the whole image
            detections = [{"bbox": [0, 0, frame.shape[1], frame.shape[0]], "class_name": "car", "confidence": 0.5}]
        for det in detections:
            crop = self._crop(frame, det["bbox"], pad=4)
            text, conf, pcrop = self.read_plate(crop)
            if not text:
                continue
            vclass = self.classifier.classify(det["class_name"], det["bbox"], frame.shape, crop)
            events.append(self._build_event(camera_code, text, vclass, det["confidence"], conf, 0.0, timestamp, pcrop, crop))
        return events

    # ------------------------------------------------------------------ sim
    def simulate_event(self, camera_code: str, known_plates=None) -> Dict:
        """Convenience passthrough to :meth:`TrafficSimulator.generate_event`."""
        return self.simulator.generate_event(camera_code, known_plates=known_plates)
