"""Exercise the yolov8-mode pipeline logic with fake detector/OCR (needs OpenCV only)."""
import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from ai_module.classifier import VehicleClassifier  # noqa: E402
from ai_module.pipeline import EVENT_KEYS, ANPRPipeline  # noqa: E402
from ai_module.plate_detector import PlateDetector  # noqa: E402
from ai_module.plate_reader import preprocess_plate  # noqa: E402


class FakeDetector:
    """One car moving down at 216 px/s (= 36 km/h with the default 720p calibration)."""

    def __init__(self):
        self.t = 0.0

    def detect(self, frame):
        cy = 150 + 216 * self.t
        self.t += 1 / 30
        return [{"bbox": [500, cy - 80, 700, cy + 80], "class_name": "car", "confidence": 0.91}]


class FakeReader:
    def read(self, img):
        return "MH12AB12O4", 0.88


def _frame():
    f = np.full((720, 1280, 3), 90, dtype="uint8")
    return f


def test_process_frame_emits_one_event_with_speed():
    p = ANPRPipeline(mode="simulation")
    p.mode = "yolov8"
    p.detector, p.plate_detector, p.plate_reader = FakeDetector(), PlateDetector(p.config), FakeReader()
    events, annotated = [], None
    for i in range(90):  # 3 s of video
        annotated, evs = p.process_frame(_frame(), "CAM-03", 1_700_000_000 + i / 30)
        events += evs
    assert len(events) == 1
    ev = events[0]
    assert tuple(ev.keys()) == EVENT_KEYS
    assert ev["speed_kmph"] == pytest.approx(36.0, abs=0.1)
    assert ev["vehicle_number_raw"] == "MH12AB12O4"
    assert ev["vehicle_class"] in ("car", "suv")
    assert ev["vehicle_image_b64"]
    assert annotated.shape == (720, 1280, 3)
    assert p.vehicle_count == 1


def test_contour_plate_detector_finds_synthetic_plate():
    img = np.full((200, 300, 3), 60, dtype="uint8")
    cv2.rectangle(img, (90, 140), (210, 170), (255, 255, 255), -1)
    cv2.putText(img, "MH12AB1234", (95, 162), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    found = PlateDetector().detect_contours(img)
    assert found is not None
    (x1, y1, x2, y2), score = found
    assert 80 <= x1 <= 120 and 130 <= y1 <= 160 and 2 <= (x2 - x1) / (y2 - y1) <= 6


def test_preprocess_plate_upscales_and_binarises():
    img = np.random.default_rng(0).integers(0, 255, (30, 120, 3), dtype="uint8")
    enhanced, binary = preprocess_plate(img)
    assert enhanced.shape[0] == 64 and set(np.unique(binary)) <= {0, 255}


def test_classifier_heuristics():
    c = VehicleClassifier()
    shape = (720, 1280, 3)
    assert c.classify("car", [0, 0, 200, 120], shape) == "car"
    assert c.classify("car", [0, 0, 300, 300], shape) == "suv"
    assert c.classify("car", [0, 0, 80, 120], shape) == "auto_rickshaw"
    assert c.classify("truck", [0, 0, 300, 300], shape) == "truck"
    assert c.classify("motorcycle", [0, 0, 40, 90], shape) == "motorcycle"
    crop = np.full((200, 200, 3), 80, dtype="uint8")
    crop[5:30, 20:90] = (0, 0, 255)    # red beacon (BGR)
    crop[5:30, 110:180] = (255, 0, 0)  # blue beacon
    assert c.classify("car", [0, 0, 200, 150], shape, crop) == "emergency"
