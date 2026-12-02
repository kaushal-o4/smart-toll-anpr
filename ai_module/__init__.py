"""TollVision AI / Computer-Vision module.

This package turns camera frames into *detection events* that the FastAPI
backend consumes at ``POST /api/v1/detections/event``.

Two operating modes exist:

* ``yolov8``     - real computer vision: YOLOv8 vehicle detection, centroid/IoU
                   tracking, two-line speed estimation, plate localisation and
                   EasyOCR plate reading.
* ``simulation`` - used automatically when the heavy libraries (ultralytics,
                   easyocr, opencv) are not installed. It generates realistic
                   synthetic events and renders a synthetic toll-lane frame so the
                   whole system can still be demonstrated end-to-end.

Heavy libraries are imported *lazily* (only inside the functions that need
them) so that ``import ai_module`` always works, even on a bare Python.
"""

from .config import AIConfig, VEHICLE_CLASSES  # noqa: F401
from .plate_validator import clean_plate, is_valid_plate, normalize_plate, validate_plate  # noqa: F401

__all__ = [
    "AIConfig",
    "VEHICLE_CLASSES",
    "clean_plate",
    "is_valid_plate",
    "normalize_plate",
    "validate_plate",
]

__version__ = "1.0.0"
