"""Central configuration for the AI module.

Why a dataclass?  Every tunable number (line positions, thresholds, speed
limit ...) lives in one place, has a documented default, and can be
overridden from environment variables or the command line without touching
the algorithm code.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

#: Vehicle class names exactly as the backend contract expects them in events.
VEHICLE_CLASSES: Tuple[str, ...] = (
    "car",
    "suv",
    "truck",
    "bus",
    "motorcycle",
    "auto_rickshaw",
    "emergency",
)

#: Mapping from event class name -> backend VehicleType code (for reference/UI).
CLASS_TO_VEHICLE_TYPE: Dict[str, str] = {
    "car": "CAR",
    "suv": "SUV",
    "truck": "TRUCK",
    "bus": "BUS",
    "motorcycle": "BIKE",
    "auto_rickshaw": "AUTO_RICKSHAW",
    "emergency": "EMERGENCY",
}

#: COCO dataset class ids produced by the pretrained yolov8n.pt model that we
#: care about, mapped to our *base* project class.  Car/SUV and
#: car/auto-rickshaw/emergency are then refined by heuristics in classifier.py.
COCO_TO_PROJECT: Dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


def _env_float(name: str, default: float) -> float:
    """Read a float from the environment, falling back to ``default``."""
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class AIConfig:
    """All tunable parameters of the ANPR pipeline.

    Line positions are *fractions of frame height* (0 = top, 1 = bottom) so the
    same config works for any resolution.  Vehicles move top -> bottom (towards
    the camera) in the default setup; the estimator also handles the reverse.
    """

    # ---- Speed estimation (two virtual lines) --------------------------------
    line1_y: float = 0.45            #: first virtual line (fraction of height)
    line2_y: float = 0.75            #: second virtual line (fraction of height)
    line_distance_m: float = 10.0    #: real-world road distance between the lines (metres)
    speed_limit_kmph: float = field(default_factory=lambda: _env_float("SPEED_LIMIT_KMPH", 30.0))
    #: pixels-per-metre used for the *instantaneous* speed estimate; if None it is
    #: derived as (pixel gap between lines) / line_distance_m.
    pixels_per_meter: Optional[float] = None

    # ---- Detection -----------------------------------------------------------
    vehicle_model_path: str = "yolov8n.pt"      #: pretrained COCO YOLOv8 nano weights
    vehicle_conf_threshold: float = 0.35        #: discard detections below this confidence
    iou_nms_threshold: float = 0.45             #: NMS IoU threshold passed to YOLO
    device: str = "cpu"                         #: "cpu" or "0" for first CUDA GPU

    # ---- Optional custom models ----------------------------------------------
    plate_model_path: Optional[str] = None       #: e.g. "license_plate_detector.pt"
    auto_rickshaw_model_path: Optional[str] = None  #: custom YOLO weights for autos
    emergency_model_path: Optional[str] = None   #: custom YOLO weights for ambulances etc.

    # ---- Plate OCR -----------------------------------------------------------
    plate_conf_threshold: float = 0.25    #: min plate-detector confidence
    ocr_conf_threshold: float = 0.30      #: min OCR confidence to accept a reading
    ocr_languages: Tuple[str, ...] = ("en",)
    ocr_allowlist: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    ocr_gpu: bool = False

    # ---- Classification heuristics -------------------------------------------
    #: a "car" whose bbox area exceeds this fraction of the frame area is an SUV
    suv_area_fraction: float = 0.045
    #: ... or whose height/width ratio exceeds this (taller, boxier body)
    suv_aspect_ratio: float = 0.85
    #: a "car" smaller than this fraction of the frame and taller-than-wide is
    #: likely an auto-rickshaw (3-wheelers are narrow and tall)
    auto_max_area_fraction: float = 0.02
    auto_min_aspect_ratio: float = 1.0
    #: fraction of saturated red+blue pixels in the top of the bbox (beacon
    #: lights) above which a vehicle is labelled "emergency"
    emergency_light_fraction: float = 0.04

    # ---- Tracking ------------------------------------------------------------
    tracker_max_distance: float = 80.0  #: max centroid jump (px) to keep the same ID
    tracker_iou_threshold: float = 0.3  #: IoU above which boxes are the same object
    tracker_max_missed: int = 15        #: frames a track may be unseen before deletion

    # ---- Backend ---------------------------------------------------------------
    api_url: str = field(default_factory=lambda: os.environ.get("TOLLVISION_API", "http://localhost:8000/api/v1"))
    api_key: str = field(default_factory=lambda: os.environ.get("AI_API_KEY", "tollvision-dev-ai-key"))
    jpeg_quality: int = 80

    def line_pixels(self, frame_height: int) -> Tuple[int, int]:
        """Return the two virtual line positions in pixels for a given frame height."""
        return int(self.line1_y * frame_height), int(self.line2_y * frame_height)

    def ppm(self, frame_height: int) -> float:
        """Pixels per metre along the road (calibration for instantaneous speed).

        If not configured explicitly, assume the pixel gap between the two
        lines corresponds to ``line_distance_m`` metres.
        """
        if self.pixels_per_meter:
            return float(self.pixels_per_meter)
        y1, y2 = self.line_pixels(frame_height)
        return max(abs(y2 - y1), 1) / self.line_distance_m
