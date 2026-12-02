"""Vehicle speed estimation using two virtual lines (plus an instantaneous estimate).

Two-line method (the one used for enforcement)
----------------------------------------------
Two horizontal lines are drawn across the road at image rows ``y1`` and
``y2``. Their real-world separation ``D`` (metres) is measured once on site
(default 10 m). For each tracked vehicle we record the timestamp ``t1`` when
its centroid crosses line 1 and ``t2`` when it crosses line 2::

    speed (m/s)   = D / (t2 - t1)
    speed (km/h)  = D / (t2 - t1) * 3.6

Example: 10 m in 1.2 s -> 8.33 m/s -> 30.0 km/h.

Crossing detection: between two consecutive centroid positions ``prev_y`` and
``cur_y`` the line ``L`` is crossed if ``(prev_y - L)`` and ``(cur_y - L)``
have different signs. The exact crossing time is **linearly interpolated**
between the two frame timestamps, which removes the 1-frame quantisation error
(important at 30 fps where one frame = 33 ms).

Works in both directions (top->bottom or bottom->top): whichever line is
crossed first starts the timer.

Instantaneous ("current") speed
-------------------------------
Pixel displacement of the centroid between the last two frames divided by
``pixels_per_meter`` (ppm calibration) and the frame interval. It is noisier
(perspective, bbox jitter) so it is only used for the on-screen overlay and
as a fallback; the per-track **average** of these readings is also exposed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class _SpeedState:
    """Per-track speed bookkeeping."""

    prev_t: Optional[float] = None
    prev_y: Optional[float] = None
    t_line1: Optional[float] = None
    t_line2: Optional[float] = None
    first_line: Optional[int] = None
    speed_kmph: Optional[float] = None       #: final two-line speed (once both crossed)
    current_kmph: Optional[float] = None     #: latest instantaneous speed
    samples: List[float] = field(default_factory=list)  #: instantaneous samples


def crossing_time(prev_y: float, cur_y: float, prev_t: float, cur_t: float, line_y: float) -> Optional[float]:
    """Return the interpolated time at which a point moving prev_y -> cur_y crosses ``line_y``.

    Returns None if the line was not crossed in this step.
    """
    a, b = prev_y - line_y, cur_y - line_y
    if a == 0 and b == 0:
        return None
    if a * b > 0:  # same side, no crossing
        return None
    if a == 0:     # was exactly on the line in the previous frame (already counted)
        return None
    frac = abs(a) / (abs(a) + abs(b))
    return prev_t + frac * (cur_t - prev_t)


def two_line_speed(distance_m: float, t1: float, t2: float) -> Optional[float]:
    """Speed in km/h from distance (m) and two crossing times (s)."""
    dt = abs(t2 - t1)
    if dt <= 1e-6:
        return None
    return distance_m / dt * 3.6


class SpeedEstimator:
    """Tracks line crossings for many vehicles and computes their speeds."""

    def __init__(self, line1_px: float, line2_px: float, distance_m: float = 10.0, pixels_per_meter: Optional[float] = None, max_kmph: float = 250.0):
        self.line1 = float(line1_px)
        self.line2 = float(line2_px)
        self.distance_m = float(distance_m)
        self.ppm = float(pixels_per_meter) if pixels_per_meter else max(abs(self.line2 - self.line1), 1.0) / self.distance_m
        self.max_kmph = max_kmph  # sanity cap to reject tracking glitches
        self.states: Dict[int, _SpeedState] = {}

    def update(self, track_id: int, cy: float, t: float) -> Optional[float]:
        """Feed the centroid y of ``track_id`` at time ``t`` (seconds).

        Returns the final two-line speed (km/h) **on the call where it becomes
        available**, otherwise None. Use :meth:`get_speed` to read it later.
        """
        st = self.states.setdefault(track_id, _SpeedState())
        result = None
        if st.prev_y is not None and st.prev_t is not None and t > st.prev_t:
            # instantaneous speed from pixel displacement
            inst = abs(cy - st.prev_y) / self.ppm / (t - st.prev_t) * 3.6
            if inst <= self.max_kmph:
                st.current_kmph = inst
                st.samples.append(inst)
                if len(st.samples) > 30:
                    st.samples.pop(0)
            # line crossings
            for idx, line in ((1, self.line1), (2, self.line2)):
                tc = crossing_time(st.prev_y, cy, st.prev_t, t, line)
                if tc is None:
                    continue
                if idx == 1 and st.t_line1 is None:
                    st.t_line1 = tc
                elif idx == 2 and st.t_line2 is None:
                    st.t_line2 = tc
                if st.first_line is None:
                    st.first_line = idx
            if st.speed_kmph is None and st.t_line1 is not None and st.t_line2 is not None:
                sp = two_line_speed(self.distance_m, st.t_line1, st.t_line2)
                if sp is not None and sp <= self.max_kmph:
                    st.speed_kmph = round(sp, 2)
                    result = st.speed_kmph
        st.prev_y, st.prev_t = cy, t
        return result

    def get_speed(self, track_id: int) -> Optional[float]:
        """Final two-line speed (km/h) or None if the vehicle has not crossed both lines."""
        st = self.states.get(track_id)
        return st.speed_kmph if st else None

    def current_speed(self, track_id: int) -> Optional[float]:
        """Latest instantaneous (pixel displacement) speed in km/h."""
        st = self.states.get(track_id)
        return round(st.current_kmph, 2) if st and st.current_kmph is not None else None

    def average_speed(self, track_id: int) -> Optional[float]:
        """Mean of the instantaneous speed samples for this track."""
        st = self.states.get(track_id)
        if not st or not st.samples:
            return None
        return round(sum(st.samples) / len(st.samples), 2)

    def has_crossed_exit(self, track_id: int) -> bool:
        """True once the vehicle has crossed the *second* line it encountered."""
        st = self.states.get(track_id)
        return bool(st and st.t_line1 is not None and st.t_line2 is not None)

    def remove(self, track_id: int) -> None:
        """Drop state for a track that disappeared."""
        self.states.pop(track_id, None)
