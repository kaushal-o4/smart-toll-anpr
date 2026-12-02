"""Optical character recognition of a cropped number plate (EasyOCR).

Why preprocess before OCR?
--------------------------
Real plates are small, blurry, unevenly lit and sometimes dirty. A few cheap
image operations make the characters much easier to read:

1. **Grayscale** - colour carries no information for character shapes.
2. **Upscale** (x2-x3, cubic) - EasyOCR's recogniser works best when
   characters are >= ~20 px tall.
3. **Bilateral filter** - removes noise while *keeping edges sharp*
   (unlike a Gaussian blur which smears character strokes).
4. **CLAHE** (Contrast-Limited Adaptive Histogram Equalisation) - boosts local
   contrast so shadows / headlight glare do not wash out characters.
5. **Otsu threshold** - automatically chooses the black/white cut-off.

We OCR both the enhanced grayscale and the binarised image and keep the
reading with the highest confidence. The allowlist ``A-Z0-9`` stops EasyOCR
from returning punctuation or lower-case letters.
"""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from .config import AIConfig

log = logging.getLogger(__name__)


def preprocess_plate(plate_img, target_height: int = 64):
    """Return ``(enhanced_gray, binary)`` versions of a BGR plate crop."""
    import cv2

    gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY) if plate_img.ndim == 3 else plate_img
    h = gray.shape[0]
    if h and h < target_height:
        scale = target_height / float(h)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.bilateralFilter(gray, 11, 17, 17)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    _, binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    return enhanced, binary


class PlateReader:
    """Lazy EasyOCR wrapper returning ``(text, confidence)``."""

    def __init__(self, config: Optional[AIConfig] = None):
        self.config = config or AIConfig()
        self._reader = None

    def load(self) -> "PlateReader":
        """Create the EasyOCR reader (downloads detection+recognition weights once)."""
        if self._reader is None:
            import easyocr  # lazy: pulls in torch

            self._reader = easyocr.Reader(list(self.config.ocr_languages), gpu=self.config.ocr_gpu, verbose=False)
        return self

    def _ocr(self, img) -> Tuple[str, float]:
        """OCR one image; join multi-line plates (two-row bike plates) top-to-bottom."""
        results = self._reader.readtext(img, allowlist=self.config.ocr_allowlist, detail=1, paragraph=False)  # type: ignore[union-attr]
        if not results:
            return "", 0.0
        # sort by the top-left y then x so two-line plates read in order
        results = sorted(results, key=lambda r: (round(r[0][0][1] / 20), r[0][0][0]))
        texts: List[str] = [r[1] for r in results]
        confs: List[float] = [float(r[2]) for r in results]
        return "".join(texts).replace(" ", "").upper(), sum(confs) / len(confs)

    def read(self, plate_img) -> Tuple[str, float]:
        """Read the plate text. Returns ``("", 0.0)`` if nothing legible was found."""
        if plate_img is None or getattr(plate_img, "size", 0) == 0:
            return "", 0.0
        self.load()
        enhanced, binary = preprocess_plate(plate_img)
        best = ("", 0.0)
        for img in (enhanced, binary):
            try:
                text, conf = self._ocr(img)
            except Exception as exc:  # pragma: no cover - runtime OCR failure
                log.warning("OCR failed: %s", exc)
                continue
            if conf > best[1] and text:
                best = (text, conf)
        return best[0], round(best[1], 4)
