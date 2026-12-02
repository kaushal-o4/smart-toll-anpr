"""Tracker should keep stable IDs for moving vehicles."""
from ai_module.tracker import CentroidTracker, iou


def _box(cx, cy, w=100, h=80):
    return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]


def test_iou_basic():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert iou([0, 0, 10, 10], [20, 20, 30, 30]) == 0.0
    assert abs(iou([0, 0, 10, 10], [5, 0, 15, 10]) - 1 / 3) < 1e-9


def test_ids_stable_for_two_moving_vehicles():
    tr = CentroidTracker(max_distance=80)
    ids_a, ids_b = set(), set()
    for f in range(30):
        dets = [
            {"bbox": _box(200, 50 + f * 12), "class_name": "car", "confidence": 0.9},
            {"bbox": _box(600, 500 - f * 10), "class_name": "truck", "confidence": 0.8},
        ]
        if f % 2:  # detection order should not matter
            dets.reverse()
        for t in tr.update(dets, f / 30):
            (ids_a if t.class_name == "car" else ids_b).add(t.track_id)
    assert len(ids_a) == 1 and len(ids_b) == 1 and ids_a != ids_b


def test_track_survives_missed_frames_then_expires():
    tr = CentroidTracker(max_missed=3)
    first = tr.update([{"bbox": _box(100, 100)}])[0].track_id
    tr.update([])  # missed 1
    tr.update([])  # missed 2
    again = tr.update([{"bbox": _box(110, 110)}])[0].track_id
    assert again == first
    for _ in range(5):
        tr.update([])
    assert first not in tr.tracks
    new = tr.update([{"bbox": _box(110, 110)}])[0].track_id
    assert new != first


def test_far_detection_gets_new_id():
    tr = CentroidTracker(max_distance=50)
    a = tr.update([{"bbox": _box(100, 100)}])[0].track_id
    b = [t.track_id for t in tr.update([{"bbox": _box(100, 100)}, {"bbox": _box(800, 400)}])]
    assert a in b and len(set(b)) == 2
    assert len(tr.tracks[a].history) == 2
