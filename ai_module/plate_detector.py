"""Licence-plate localisation inside a vehicle crop.

Two strategies:

1. **YOLO plate model** (preferred, if ``plate_model_path`` such as
   ``license_plate_detector.pt`` is configured): a detector fine-tuned on
   plate images returns the plate box directly.
2. **Classical OpenCV pipeline** (fallback, no training needed):

   a. Grayscale + **black-hat** morphology: highlights dark characters on a
      light plate background (black-hat = closing(img) - img).
   b. **Sobel-x** gradient: plate text produces many strong *vertical* edges.
   c. Gaussian blur + morphological **closing** with a wide rectangular kernel
      merges neighbouring character edges into one blob.
   d. **Otsu threshold** turns the blob map into a binary mask.
   e. **Contours** are padded to the plate border and filtered by aspect ratio (Indian plates are ~2-6x wider
      than tall), size and position (plates are usually in the lower half).
   The best-scoring box is returned.
"""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from .config import AIConfig

log = logging.getLogger(__name__)

Box = Tuple[int, int, int, int]  # x1, y1, x2, y2 in crop coordinates


class PlateDetector:
    """Find the number plate box in a vehicle image crop."""

    def __init__(self, config: Optional[AIConfig] = None):
        self.config = config or AIConfig()
        self._yolo = None
        self._yolo_failed = False

    def _load_yolo(self):
        """Lazily load the optional YOLO plate model; remember failures."""
        if self._yolo is None and not self._yolo_failed and self.config.plate_model_path:
            try:
                from ultralytics import YOLO

                self._yolo = YOLO(self.config.plate_model_path)
            except Exception as exc:
                log.warning("Plate YOLO model unavailable (%s); using OpenCV contours", exc)
                self._yolo_failed = True
        return self._yolo

    def detect(self, crop) -> Optional[Tuple[Box, float]]:
        """Return ``((x1, y1, x2, y2), confidence)`` of the most likely plate, or None."""
        if crop is None or getattr(crop, "size", 0) == 0:
            return None
        model = self._load_yolo()
        if model is not None:
            res = model.predict(crop, conf=self.config.plate_conf_threshold, verbose=False)
            best = None
            for r in res:
                for xyxy, conf in zip(r.boxes.xyxy.tolist(), r.boxes.conf.tolist()):
                    if best is None or conf > best[1]:
                        best = (tuple(int(v) for v in xyxy), float(conf))
            if best:
                return best  # type: ignore[return-value]
        return self.detect_contours(crop)

    @staticmethod
    def candidate_boxes(crop) -> List[Tuple[Box, float]]:
        """OpenCV morphology/contour plate candidates with a heuristic score (0..1)."""
        import cv2
        import numpy as np

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        h, w = gray.shape[:2]
        rect_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (13, 5))
        blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, rect_kernel)

        grad = cv2.Sobel(blackhat, ddepth=cv2.CV_32F, dx=1, dy=0, ksize=-1)
        grad = np.absolute(grad)
        mn, mx = float(grad.min()), float(grad.max())
        grad = ((grad - mn) / (mx - mn + 1e-6) * 255).astype("uint8")

        grad = cv2.GaussianBlur(grad, (5, 5), 0)
        grad = cv2.morphologyEx(grad, cv2.MORPH_CLOSE, rect_kernel)
        _, thresh = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        thresh = cv2.erode(thresh, None, iterations=2)
        thresh = cv2.dilate(thresh, None, iterations=2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        out: List[Tuple[Box, float]] = []
        for c in contours:
            x, y, bw, bh = cv2.boundingRect(c)
            if bh == 0:
                continue
            # the blob hugs the characters; grow it to the plate border
            # (plates have a margin of roughly half a character height)
            py, px = int(round(bh * 0.5)), int(round(bw * 0.06))
            x, y = max(0, x - px), max(0, y - py)
            bw, bh = min(w - x, bw + 2 * px), min(h - y, bh + 2 * py)
            ar = bw / float(bh)
            area_frac = (bw * bh) / float(w * h)
            if not (2.0 <= ar <= 6.0) or area_frac < 0.005 or area_frac > 0.25:
                continue
            # score: aspect close to ~4, lower in the crop, reasonable size
            ar_score = 1.0 - min(abs(ar - 4.0) / 4.0, 1.0)
            pos_score = (y + bh / 2.0) / h
            size_score = min(area_frac / 0.05, 1.0)
            score = 0.5 * ar_score + 0.3 * pos_score + 0.2 * size_score
            out.append(((x, y, x + bw, y + bh), round(score, 3)))
        out.sort(key=lambda b: b[1], reverse=True)
        return out

    def detect_contours(self, crop) -> Optional[Tuple[Box, float]]:
        """Best candidate from :meth:`candidate_boxes` (None if nothing plate-like)."""
        try:
            cands = self.candidate_boxes(crop)
        except ImportError:
            return None
        return cands[0] if cands else None
