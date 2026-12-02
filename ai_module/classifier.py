"""Map raw detector classes to the 7 project vehicle classes.

The pretrained COCO model only knows *car, motorcycle, bus, truck*. The toll
tariff needs finer classes, so we refine with simple, explainable heuristics:

* **SUV vs car** - SUVs are bigger and boxier. A "car" box whose area is a
  large fraction of the frame, or whose height/width ratio is high, is an SUV.
* **Auto-rickshaw** - three-wheelers are small *and* taller than wide, and are
  often detected by COCO as a small "car" (or sometimes "motorcycle"). A
  custom-trained model can be plugged in via ``auto_rickshaw_model_path``.
* **Emergency** - ambulances / fire / police vehicles have red & blue beacon
  lights. We count strongly saturated red and blue pixels in the top 30 % of
  the box; if both colours are present above a threshold -> emergency. A
  custom model can be plugged in via ``emergency_model_path``.

Output names are the lowercase strings required by the backend contract:
``car, suv, truck, bus, motorcycle, auto_rickshaw, emergency``.
"""

from __future__ import annotations

from typing import Optional, Sequence

from .config import VEHICLE_CLASSES, AIConfig


def beacon_light_fraction(crop) -> float:
    """Fraction of pixels in the top 30 % of ``crop`` that are bright red AND blue (min of both).

    Uses HSV: red hue in [0,10] U [170,180], blue hue in [100,130], with high
    saturation and value. Returns 0.0 if OpenCV is unavailable.
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        return 0.0
    if crop is None or getattr(crop, "size", 0) == 0:
        return 0.0
    top = crop[: max(1, int(crop.shape[0] * 0.3))]
    hsv = cv2.cvtColor(top, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    bright = (s > 150) & (v > 180)
    red = bright & ((h <= 10) | (h >= 170))
    blue = bright & (h >= 100) & (h <= 130)
    total = float(top.shape[0] * top.shape[1])
    return float(min(np.count_nonzero(red), np.count_nonzero(blue)) / total) * 2.0


class VehicleClassifier:
    """Refines a detector class into one of :data:`VEHICLE_CLASSES`."""

    def __init__(self, config: Optional[AIConfig] = None):
        self.config = config or AIConfig()

    def classify(self, base_class: str, bbox: Sequence[float], frame_shape: Sequence[int], crop=None) -> str:
        """Return the project class for a detection.

        :param base_class: detector output ("car", "motorcycle", "bus", "truck",
                           or a custom-model class like "auto_rickshaw").
        :param bbox: ``(x1, y1, x2, y2)`` in frame pixels.
        :param frame_shape: ``frame.shape`` (h, w[, c]).
        :param crop: optional BGR vehicle crop used for the colour heuristic.
        """
        cfg = self.config
        if base_class in ("auto_rickshaw", "emergency"):
            return base_class  # custom model already decided
        x1, y1, x2, y2 = bbox
        bw, bh = max(x2 - x1, 1.0), max(y2 - y1, 1.0)
        frame_area = float(frame_shape[0] * frame_shape[1]) or 1.0
        area_frac = (bw * bh) / frame_area
        aspect = bh / bw  # height / width

        if crop is not None and base_class in ("car", "bus", "truck") and beacon_light_fraction(crop) >= cfg.emergency_light_fraction:
            return "emergency"
        if base_class == "car":
            if area_frac <= cfg.auto_max_area_fraction and aspect >= cfg.auto_min_aspect_ratio:
                return "auto_rickshaw"
            if area_frac >= cfg.suv_area_fraction or aspect >= cfg.suv_aspect_ratio:
                return "suv"
            return "car"
        if base_class == "motorcycle":
            # a "motorcycle" box that is wide (aspect < 1) and not tiny is
            # usually a 3-wheeler seen head-on
            if aspect < 1.0 and area_frac > cfg.auto_max_area_fraction / 2:
                return "auto_rickshaw"
            return "motorcycle"
        if base_class in VEHICLE_CLASSES:
            return base_class
        return "car"
