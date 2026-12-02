"""Bridge between the backend and the (optional) `ai_module` package.

The AI module lives at the repository root and may pull in heavy libraries
(YOLOv8, EasyOCR, OpenCV). The backend must keep working without them, so:

1. The repo root is put on sys.path and `ai_module` is imported *lazily*
   inside try/except the first time it is needed.
2. If the import (or a call) fails, a small built-in fallback simulator is
   used that generates plausible events and draws JPEG frames with Pillow.
"""
from __future__ import annotations

import io
import logging
import random
import sys
import threading
import time
from datetime import datetime
from typing import Any

from app.core.config import REPO_ROOT

logger = logging.getLogger("tollvision.ai")

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_lock = threading.Lock()
_simulator: Any = None
_pipeline: Any = None
_pipeline_failed = False


# ---------------------------------------------------------------- fallback
STATES = ["MH", "MH", "MH", "KA", "DL", "GJ", "TN", "UP", "RJ", "MP", "TS", "KL", "HR", "PB", "WB"]
CLASSES = [("car", 45), ("suv", 15), ("motorcycle", 14), ("truck", 8), ("bus", 6), ("auto_rickshaw", 10),
           ("emergency", 2)]
NOISE = {"0": "O", "1": "I", "5": "S", "8": "B"}


class FallbackSimulator:
    """Minimal stand-in for ai_module.simulator.TrafficSimulator (Pillow only)."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)

    def random_plate(self) -> str:
        """Random valid standard Indian plate e.g. MH12AB1234."""
        r = self.rng
        series = "".join(r.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(r.choice((1, 2, 2, 2))))
        return f"{r.choice(STATES)}{r.randint(1, 50):02d}{series}{r.randint(1, 9999):04d}"

    def generate_event(self, camera_code: str, known_plates: list[str] | None = None) -> dict:
        """Synthesize one detection event body (same shape as POST /detections/event)."""
        r = self.rng
        plate = r.choice(known_plates) if known_plates and r.random() < 0.8 else self.random_plate()
        raw = plate
        if r.random() < 0.15:  # simulate OCR confusion in the last 4 digits
            tail = "".join(NOISE.get(c, c) for c in raw[-4:])
            raw = f"{raw[:2]} {raw[2:-4]}-{tail}"
        vclass = r.choices([c for c, _ in CLASSES], weights=[w for _, w in CLASSES])[0]
        speed = round(max(5.0, r.gauss(24, 7)), 1)
        return {"camera_code": camera_code, "vehicle_number_raw": raw, "vehicle_class": vclass,
                "confidence": round(r.uniform(0.8, 0.98), 3), "plate_confidence": round(r.uniform(0.7, 0.98), 3),
                "speed_kmph": speed, "timestamp": datetime.now().isoformat(timespec="seconds"),
                "plate_image_b64": None, "vehicle_image_b64": None}

    @staticmethod
    def _font(size: int):
        from PIL import ImageFont
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # very old Pillow
            return ImageFont.load_default()

    def render_plate(self, text: str) -> bytes:
        """White Indian-style plate JPEG with the given text."""
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (240, 60), (250, 250, 250))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 239, 59], outline=(20, 20, 20), width=3)
        d.rectangle([4, 4, 26, 55], fill=(30, 60, 160))
        d.text((6, 38), "IND", fill="white", font=self._font(10))
        d.text((34, 14), text[:12], fill=(10, 10, 10), font=self._font(26))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)
        return buf.getvalue()

    def render_frame(self, camera_code: str, detections: list[dict] | None = None, speed_limit: float = 30.0) -> bytes:
        """Synthetic road scene with moving boxes, HUD and timestamp."""
        from PIL import Image, ImageDraw
        w, h, now = 960, 540, time.time()
        img = Image.new("RGB", (w, h), (46, 90, 52))
        d = ImageDraw.Draw(img)
        d.polygon([(330, 70), (630, 70), (940, h), (20, h)], fill=(70, 72, 78))
        off = (now * 120) % 60
        for frac in (1 / 3, 2 / 3):
            y = 70 + off - 60
            while y < h:
                ya, yb = max(70, y), min(h, y + 30)
                xa = 330 + frac * 300 + (ya - 70) / (h - 70) * ((20 + frac * 920) - (330 + frac * 300))
                xb = 330 + frac * 300 + (yb - 70) / (h - 70) * ((20 + frac * 920) - (330 + frac * 300))
                d.line([(xa, ya), (xb, yb)], fill=(225, 225, 210), width=2)
                y += 60
        dets = detections or [{"vehicle_class": c, "vehicle_number_raw": self.random_plate(), "speed_kmph": 20 + 7 * i}
                              for i, c in enumerate(("car", "truck", "motorcycle"))]
        for i, det in enumerate(dets[:4]):
            frac = ((now / 6.0) + i * 0.37) % 1.0
            y = 80 + frac * (h - 120)
            s = 0.4 + 0.6 * (y / h)
            lane = (1 / 6, 3 / 6, 5 / 6)[i % 3]
            cx = 330 + lane * 300 + (y - 70) / (h - 70) * ((20 + lane * 920) - (330 + lane * 300))
            bw, bh = 150 * s, 100 * s
            spd = float(det.get("speed_kmph") or 0)
            col = (230, 60, 60) if spd > speed_limit else (60, 220, 90)
            d.rectangle([cx - bw / 2, y - bh / 2, cx + bw / 2, y + bh / 2], fill=(40, 90, 160), outline=col, width=3)
            label = f"{det.get('vehicle_class', 'car')} {det.get('vehicle_number_raw', '')} {spd:.0f}km/h"
            d.rectangle([cx - bw / 2, y - bh / 2 - 16, cx - bw / 2 + 7 * len(label), y - bh / 2], fill=col)
            d.text((cx - bw / 2 + 2, y - bh / 2 - 15), label, fill="black", font=self._font(12))
        d.rectangle([0, 0, w, 32], fill=(15, 18, 25))
        d.text((10, 8), f"{camera_code}  |  {datetime.now():%Y-%m-%d %H:%M:%S}  |  SIMULATION  |  limit {speed_limit:.0f} km/h",
               fill=(255, 255, 255), font=self._font(14))
        d.ellipse([w - 24, 10, w - 12, 22], fill=(230, 40, 40) if int(now * 2) % 2 else (90, 20, 20))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=75)
        return buf.getvalue()


# ---------------------------------------------------------------- accessors
def get_simulator() -> Any:
    """Return a TrafficSimulator from ai_module, or the fallback if unavailable (cached)."""
    global _simulator
    with _lock:
        if _simulator is None:
            try:
                from ai_module.simulator import TrafficSimulator  # type: ignore
                _simulator = TrafficSimulator(seed=None)
                logger.info("AI simulator: ai_module.simulator.TrafficSimulator")
            except Exception as exc:  # noqa: BLE001
                logger.warning("ai_module simulator unavailable (%s); using built-in fallback", exc)
                _simulator = FallbackSimulator()
        return _simulator


def get_pipeline() -> Any | None:
    """Return an ai_module ANPRPipeline (mode auto) or None if it cannot be loaded."""
    global _pipeline, _pipeline_failed
    with _lock:
        if _pipeline is None and not _pipeline_failed:
            try:
                from ai_module.pipeline import ANPRPipeline  # type: ignore
                _pipeline = ANPRPipeline(mode="auto")
                logger.info("AI pipeline loaded, mode=%s", getattr(_pipeline, "mode", "?"))
            except Exception as exc:  # noqa: BLE001
                logger.warning("ai_module pipeline unavailable (%s); simulation fallback", exc)
                _pipeline_failed = True
        return _pipeline


def ai_mode() -> str:
    """'yolov8' when real CV is active, otherwise 'simulation'."""
    p = get_pipeline()
    mode = getattr(p, "mode", "simulation") if p else "simulation"
    return "yolov8" if mode == "yolov8" else "simulation"


def generate_event(camera_code: str, known_plates: list[str] | None = None) -> dict:
    """One synthetic event; falls back to the built-in generator if ai_module raises."""
    try:
        return get_simulator().generate_event(camera_code, known_plates=known_plates)
    except Exception:  # noqa: BLE001
        logger.debug("simulator.generate_event failed", exc_info=True)
        return FallbackSimulator().generate_event(camera_code, known_plates)


def render_frame(camera_code: str, detections: list[dict] | None = None, speed_limit: float = 30.0) -> bytes:
    """JPEG frame for camera snapshot/stream (never raises)."""
    sim = get_simulator()
    try:
        try:
            return sim.render_frame(camera_code, detections, speed_limit=speed_limit)
        except TypeError:
            return sim.render_frame(camera_code, detections)
    except Exception:  # noqa: BLE001
        logger.debug("render_frame failed, using fallback", exc_info=True)
        return FallbackSimulator().render_frame(camera_code, detections, speed_limit)


def render_plate(text: str) -> bytes | None:
    """JPEG of a number plate (used as evidence when the event had no crop)."""
    sim = get_simulator()
    try:
        return sim.render_plate(text)
    except Exception:  # noqa: BLE001
        try:
            return FallbackSimulator().render_plate(text)
        except Exception:  # noqa: BLE001
            return None


def process_image(image_bytes: bytes, camera_code: str) -> list[dict]:
    """Run ANPR on an uploaded image; in simulation mode synthesize one event instead."""
    p = get_pipeline()
    if p is not None:
        try:
            events = p.process_image(image_bytes, camera_code)
            if events:
                return list(events)
        except Exception:  # noqa: BLE001
            logger.warning("pipeline.process_image failed", exc_info=True)
    return [generate_event(camera_code)]


