"""Vehicle detection with YOLOv8 (Ultralytics).

Why YOLOv8n?
------------
YOLO ("You Only Look Once") is a single-stage detector: one forward pass of a
CNN predicts all bounding boxes + class scores at once, which makes it fast
enough for real-time video on a CPU. The *nano* variant (``yolov8n.pt``,
~3 M parameters) is pretrained on the COCO dataset, whose classes already
include car (2), motorcycle (3), bus (5) and truck (7) - so no training is
needed for basic vehicle detection.

``ultralytics`` is imported lazily inside :meth:`VehicleDetector.load` so
that the rest of the package works without it (simulation mode).
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from .config import COCO_TO_PROJECT, AIConfig

log = logging.getLogger(__name__)


class VehicleDetector:
    """Thin wrapper around an Ultralytics YOLO model returning plain dicts."""

    def __init__(self, config: Optional[AIConfig] = None):
        self.config = config or AIConfig()
        self.model = None
        self.extra_models: Dict[str, object] = {}  # custom auto/emergency weights

    def load(self) -> "VehicleDetector":
        """Import ultralytics and load weights (downloads yolov8n.pt on first use)."""
        if self.model is not None:
            return self
        from ultralytics import YOLO  # lazy: heavy import (torch)

        self.model = YOLO(self.config.vehicle_model_path)
        for name, path in (("auto_rickshaw", self.config.auto_rickshaw_model_path), ("emergency", self.config.emergency_model_path)):
            if path:
                try:
                    self.extra_models[name] = YOLO(path)
                except Exception as exc:  # pragma: no cover - optional weights
                    log.warning("Could not load %s model %s: %s", name, path, exc)
        return self

    def detect(self, frame) -> List[Dict]:
        """Run detection on a BGR numpy frame.

        Returns ``[{"bbox": [x1, y1, x2, y2], "class_name": str, "confidence": float, "coco_id": int}]``
        restricted to vehicle classes and above the confidence threshold.
        """
        if frame is None or getattr(frame, "size", 0) == 0:
            return []  # (ultralytics would otherwise fall back to its demo images)
        self.load()
        results = self.model.predict(  # type: ignore[union-attr]
            frame,
            conf=self.config.vehicle_conf_threshold,
            iou=self.config.iou_nms_threshold,
            classes=list(COCO_TO_PROJECT.keys()),
            device=self.config.device,
            verbose=False,
        )
        detections: List[Dict] = []
        for r in results:
            boxes = getattr(r, "boxes", None)
            if boxes is None:
                continue
            for xyxy, conf, cls in zip(boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist()):
                coco_id = int(cls)
                if coco_id not in COCO_TO_PROJECT:
                    continue
                detections.append(
                    {
                        "bbox": [float(v) for v in xyxy],
                        "class_name": COCO_TO_PROJECT[coco_id],
                        "confidence": round(float(conf), 4),
                        "coco_id": coco_id,
                    }
                )
        detections.extend(self._detect_custom(frame))
        return detections

    def _detect_custom(self, frame) -> List[Dict]:
        """Run optional custom models (auto-rickshaw / emergency) if configured.

        Each custom model is assumed to be single-class; its boxes are tagged
        with that class and later merged/deduplicated by the classifier/tracker.
        """
        out: List[Dict] = []
        for name, model in self.extra_models.items():
            try:
                res = model.predict(frame, conf=self.config.vehicle_conf_threshold, device=self.config.device, verbose=False)  # type: ignore[attr-defined]
            except Exception as exc:  # pragma: no cover
                log.warning("custom model %s failed: %s", name, exc)
                continue
            for r in res:
                for xyxy, conf in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist()):
                    out.append({"bbox": [float(v) for v in xyxy], "class_name": name, "confidence": round(float(conf), 4), "coco_id": -1})
        return out
