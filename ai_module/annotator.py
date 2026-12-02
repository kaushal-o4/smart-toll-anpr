"""Draw detection results on video frames (OpenCV).

The annotated frame is what operators see on the Live Camera page and what
is saved as evidence, so it shows everything needed to justify a toll or a
fine: box + class + confidence, track ID, plate text, speed (red when above
the limit), the two speed-measurement lines, timestamp, FPS and vehicle count.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Iterable, Optional

# BGR colours
GREEN = (60, 200, 60)
RED = (40, 40, 230)
YELLOW = (0, 215, 255)
CYAN = (230, 200, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

CLASS_COLORS = {
    "car": (230, 160, 40),
    "suv": (200, 110, 30),
    "truck": (40, 140, 240),
    "bus": (40, 200, 240),
    "motorcycle": (200, 80, 200),
    "auto_rickshaw": (60, 220, 160),
    "emergency": (60, 60, 240),
}


def _label(img, text: str, org, color, scale: float = 0.5) -> None:
    """Text with a filled background box for readability."""
    import cv2

    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
    x, y = int(org[0]), int(max(org[1], th + 4))
    cv2.rectangle(img, (x, y - th - 4), (x + tw + 4, y + base - 2), color, -1)
    cv2.putText(img, text, (x + 2, y - 3), cv2.FONT_HERSHEY_SIMPLEX, scale, WHITE, 1, cv2.LINE_AA)


def draw_lines(img, line1_y: int, line2_y: int) -> None:
    """Draw the two virtual speed lines with labels."""
    import cv2

    w = img.shape[1]
    cv2.line(img, (0, line1_y), (w, line1_y), YELLOW, 2)
    cv2.line(img, (0, line2_y), (w, line2_y), CYAN, 2)
    _label(img, "LINE 1", (5, line1_y - 2), (0, 140, 170), 0.45)
    _label(img, "LINE 2", (5, line2_y - 2), (150, 120, 0), 0.45)


def annotate(
    frame,
    tracks: Iterable[Dict],
    line1_y: int,
    line2_y: int,
    speed_limit: float = 30.0,
    fps: Optional[float] = None,
    vehicle_count: int = 0,
    camera_code: str = "",
    timestamp: Optional[datetime] = None,
):
    """Return a copy of ``frame`` with all overlays drawn.

    ``tracks`` items: ``{"track_id", "bbox", "class_name", "confidence",
    "plate"?, "speed"?}``.
    """
    import cv2

    img = frame.copy()
    draw_lines(img, line1_y, line2_y)
    for t in tracks:
        x1, y1, x2, y2 = (int(v) for v in t["bbox"])
        cls = t.get("class_name", "car")
        speed = t.get("speed")
        over = speed is not None and speed > speed_limit
        color = RED if over else CLASS_COLORS.get(cls, GREEN)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        _label(img, f"#{t.get('track_id', '?')} {cls} {t.get('confidence', 0):.2f}", (x1, y1 - 2), color)
        lines = []
        if t.get("plate"):
            lines.append(str(t["plate"]))
        if speed is not None:
            lines.append(f"{speed:.1f} km/h" + (" OVERSPEED" if over else ""))
        for i, txt in enumerate(lines):
            _label(img, txt, (x1, y2 + 18 + i * 20), RED if (over and "km/h" in txt) else (50, 50, 50))
    # header overlay
    ts = (timestamp or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    header = f"{camera_code}  {ts}  Vehicles: {vehicle_count}" + (f"  FPS: {fps:.1f}" if fps else "") + f"  Limit: {speed_limit:.0f} km/h"
    cv2.rectangle(img, (0, 0), (img.shape[1], 26), (20, 20, 20), -1)
    cv2.putText(img, header, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA)
    return img
