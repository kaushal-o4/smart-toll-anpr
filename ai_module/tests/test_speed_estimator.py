"""Speed estimator maths: known pixel crossings -> expected km/h."""
import pytest

from ai_module.speed_estimator import SpeedEstimator, crossing_time, two_line_speed


def test_two_line_formula():
    # 10 m in 1.2 s = 8.333 m/s = 30 km/h
    assert two_line_speed(10, 0.0, 1.2) == pytest.approx(30.0)
    assert two_line_speed(10, 5.0, 4.0) == pytest.approx(36.0)  # order independent
    assert two_line_speed(10, 1.0, 1.0) is None


def test_crossing_time_interpolation():
    # moves from y=90 at t=0 to y=110 at t=1 -> crosses y=100 at t=0.5
    assert crossing_time(90, 110, 0.0, 1.0, 100) == pytest.approx(0.5)
    assert crossing_time(90, 95, 0.0, 1.0, 100) is None
    assert crossing_time(110, 90, 0.0, 1.0, 105) == pytest.approx(0.25)  # upward motion


def _drive(est, tid, y_start, px_per_s, fps, seconds):
    out = None
    for i in range(int(seconds * fps) + 1):
        t = i / fps
        r = est.update(tid, y_start + px_per_s * t, t)
        out = r if r is not None else out
    return out


def test_constant_speed_vehicle_36kmph():
    # lines at 200 and 400 px, 10 m apart -> 20 px/m. 36 km/h = 10 m/s = 200 px/s.
    est = SpeedEstimator(200, 400, distance_m=10)
    speed = _drive(est, 1, 100, 200, fps=30, seconds=2.5)
    assert speed == pytest.approx(36.0, abs=0.01)
    assert est.get_speed(1) == pytest.approx(36.0, abs=0.01)
    assert est.has_crossed_exit(1)
    assert est.current_speed(1) == pytest.approx(36.0, abs=0.01)
    assert est.average_speed(1) == pytest.approx(36.0, abs=0.01)


def test_overspeed_and_reverse_direction():
    est = SpeedEstimator(200, 400, distance_m=10)
    # 72 km/h = 20 m/s = 400 px/s, moving upward (bottom -> top)
    speed = _drive(est, 7, 500, -400, fps=25, seconds=1.5)
    assert speed == pytest.approx(72.0, abs=0.01)


def test_low_fps_interpolation_is_exact():
    est = SpeedEstimator(200, 400, distance_m=10)
    speed = _drive(est, 2, 150, 100, fps=3, seconds=4)  # 18 km/h sampled at 3 fps
    assert speed == pytest.approx(18.0, abs=0.01)


def test_not_crossed_returns_none():
    est = SpeedEstimator(200, 400, distance_m=10)
    _drive(est, 3, 100, 50, fps=10, seconds=2)  # reaches y=200 only
    assert est.get_speed(3) is None
    assert not est.has_crossed_exit(3)
