"""Simple multi-object tracker (centroid distance + IoU), numpy only.

Why do we need tracking?
------------------------
A detector works on single frames: it says *"there is a car here"* but not
*"this is the same car as in the previous frame"*. Speed estimation and
"one toll event per vehicle" both need a **stable ID per vehicle** across
frames. Full trackers (SORT/DeepSORT/ByteTrack) add Kalman filters and
appearance features; for a fixed toll-lane camera with slow vehicles, greedy
matching on IoU + centroid distance is accurate enough and easy to explain.

Algorithm per frame
-------------------
1. Build a cost for every (existing track, new detection) pair:
   ``cost = 1 - IoU`` if IoU >= threshold, else normalised centroid distance
   (only if distance <= ``max_distance``), else "impossible".
2. Greedily assign the lowest-cost pairs first (each track/detection used once).
3. Unmatched detections start new tracks with a fresh incremental ID.
4. Unmatched tracks increment ``missed``; after ``max_missed`` frames they are removed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

BBox = Tuple[float, float, float, float]  # x1, y1, x2, y2


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Intersection-over-Union of two ``(x1, y1, x2, y2)`` boxes (0..1)."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return float(inter / union) if union > 0 else 0.0


def centroid(b: Sequence[float]) -> Tuple[float, float]:
    """Centre point ``(cx, cy)`` of a box."""
    return ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)


@dataclass
class Track:
    """State kept for one tracked vehicle."""

    track_id: int
    bbox: BBox
    class_name: str = "car"
    confidence: float = 0.0
    missed: int = 0                 #: consecutive frames without a matching detection
    hits: int = 1                   #: total frames matched
    history: List[Tuple[float, float, float]] = field(default_factory=list)  #: (t, cx, cy)
    data: Dict[str, object] = field(default_factory=dict)  #: free slot (speed, plate, event_sent ...)

    @property
    def centroid(self) -> Tuple[float, float]:
        return centroid(self.bbox)


class CentroidTracker:
    """Greedy IoU / centroid-distance tracker that assigns stable integer IDs."""

    def __init__(self, max_distance: float = 80.0, iou_threshold: float = 0.3, max_missed: int = 15, history_len: int = 60):
        self.max_distance = max_distance
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self.history_len = history_len
        self.tracks: Dict[int, Track] = {}
        self._next_id = 1

    def reset(self) -> None:
        """Forget all tracks (e.g. when the video source changes)."""
        self.tracks.clear()
        self._next_id = 1

    def _cost(self, track: Track, det_bbox: Sequence[float]) -> Optional[float]:
        """Matching cost (lower is better) or None if the pair cannot match."""
        ov = iou(track.bbox, det_bbox)
        if ov >= self.iou_threshold:
            return 1.0 - ov  # in [0, 0.7]
        tc, dc = track.centroid, centroid(det_bbox)
        dist = float(np.hypot(tc[0] - dc[0], tc[1] - dc[1]))
        if dist <= self.max_distance:
            return 1.0 + dist / self.max_distance  # in [1, 2]: always worse than an IoU match
        return None

    def update(self, detections: List[Dict], timestamp: float = 0.0) -> List[Track]:
        """Match ``detections`` (dicts with ``bbox`` [+ class_name, confidence]) to tracks.

        Returns the list of tracks *seen in this frame* (missed tracks are not
        returned but are kept internally until ``max_missed`` is exceeded).
        """
        track_ids = list(self.tracks.keys())
        pairs: List[Tuple[float, int, int]] = []
        for ti, tid in enumerate(track_ids):
            for di, det in enumerate(detections):
                c = self._cost(self.tracks[tid], det["bbox"])
                if c is not None:
                    pairs.append((c, ti, di))
        pairs.sort(key=lambda p: p[0])

        used_t, used_d = set(), set()
        active: List[Track] = []
        for _, ti, di in pairs:
            if ti in used_t or di in used_d:
                continue
            used_t.add(ti)
            used_d.add(di)
            tr = self.tracks[track_ids[ti]]
            self._apply(tr, detections[di], timestamp)
            tr.hits += 1
            tr.missed = 0
            active.append(tr)

        # unmatched tracks age out
        for ti, tid in enumerate(track_ids):
            if ti not in used_t:
                self.tracks[tid].missed += 1
                if self.tracks[tid].missed > self.max_missed:
                    del self.tracks[tid]

        # unmatched detections become new tracks
        for di, det in enumerate(detections):
            if di in used_d:
                continue
            tr = Track(track_id=self._next_id, bbox=tuple(map(float, det["bbox"])))  # type: ignore[arg-type]
            self._next_id += 1
            self._apply(tr, det, timestamp)
            self.tracks[tr.track_id] = tr
            active.append(tr)
        return active

    def _apply(self, tr: Track, det: Dict, timestamp: float) -> None:
        """Copy detection fields into the track and append to its centroid history."""
        tr.bbox = tuple(map(float, det["bbox"]))  # type: ignore[assignment]
        tr.class_name = det.get("class_name", tr.class_name)
        tr.confidence = float(det.get("confidence", tr.confidence))
        cx, cy = tr.centroid
        tr.history.append((float(timestamp), cx, cy))
        if len(tr.history) > self.history_len:
            tr.history.pop(0)
