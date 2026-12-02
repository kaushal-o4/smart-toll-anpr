"""Simulator events must match the backend contract; frames must be JPEGs."""
import base64
import io
from collections import Counter

from ai_module.config import VEHICLE_CLASSES
from ai_module.pipeline import EVENT_KEYS, ANPRPipeline
from ai_module.plate_validator import is_valid_plate, normalize_plate
from ai_module.simulator import TrafficSimulator

JPEG_MAGIC = b"\xff\xd8"


def test_event_shape_and_types():
    sim = TrafficSimulator(seed=1)
    for _ in range(50):
        ev = sim.generate_event("CAM-01")
        assert tuple(ev.keys()) == EVENT_KEYS
        assert ev["camera_code"] == "CAM-01"
        assert ev["vehicle_class"] in VEHICLE_CLASSES
        assert 0 <= ev["confidence"] <= 1 and 0 <= ev["plate_confidence"] <= 1
        assert 5 <= ev["speed_kmph"] <= 80
        assert "T" in ev["timestamp"]
        assert isinstance(ev["vehicle_number_raw"], str) and ev["vehicle_number_raw"]


def test_noisy_plates_normalize_back_to_valid():
    sim = TrafficSimulator(seed=7, noise_rate=1.0, include_images=False)
    for _ in range(300):
        truth = sim.random_plate()
        assert is_valid_plate(truth), truth
        assert normalize_plate(sim.add_ocr_noise(truth)) == truth


def test_known_plates_preferred_and_distributions():
    sim = TrafficSimulator(seed=3, include_images=False)
    known = ["MH12AB1234", "KA01MJ4567"]
    evs = [sim.generate_event("CAM-02", known_plates=known) for _ in range(2000)]
    known_share = sum(normalize_plate(e["vehicle_number_raw"]) in known for e in evs) / len(evs)
    assert 0.74 < known_share < 0.86
    over = sum(e["speed_kmph"] > 30 for e in evs) / len(evs)
    assert 0.07 < over < 0.20
    cls = Counter(e["vehicle_class"] for e in evs)
    assert cls["car"] > cls["suv"] > cls["emergency"]
    assert set(cls) <= set(VEHICLE_CLASSES)


def test_event_images_are_base64_jpeg():
    ev = TrafficSimulator(seed=2).generate_event("CAM-01")
    for k in ("plate_image_b64", "vehicle_image_b64"):
        assert base64.b64decode(ev[k])[:2] == JPEG_MAGIC


def test_render_frame_jpeg_and_animates():
    sim = TrafficSimulator(seed=1)
    a = sim.render_frame("CAM-01", now=1_000_000.0)
    b = sim.render_frame("CAM-01", now=1_000_000.5)
    assert a[:2] == JPEG_MAGIC and b[:2] == JPEG_MAGIC
    assert a != b


def test_render_frame_pillow_fallback():
    from PIL import Image

    sim = TrafficSimulator(seed=1, prefer_cv2=False)
    jpg = sim.render_frame("CAM-03", detections=[{"class_name": "bus", "plate": "MH12AB1234", "speed": 42.0}])
    assert jpg[:2] == JPEG_MAGIC
    assert Image.open(io.BytesIO(jpg)).size == (960, 540)


def test_pipeline_simulation_mode():
    p = ANPRPipeline(mode="simulation", seed=5)
    assert p.mode == "simulation"
    evs = p.process_image(b"not-an-image", "CAM-01")
    assert len(evs) == 1 and tuple(evs[0].keys()) == EVENT_KEYS


def test_auto_mode_resolves():
    assert ANPRPipeline(mode="auto").mode in ("yolov8", "simulation")
