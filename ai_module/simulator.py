"""Traffic simulator: realistic synthetic detections + synthetic camera frames.

Why a simulator?
----------------
YOLOv8 + EasyOCR need PyTorch, which is not always installable (e.g. on very
new Python versions or low-end lab PCs). The simulator lets the *whole system*
(backend toll logic, fines, dashboards, live camera page) be demonstrated
without them. It is deliberately realistic:

* plates follow real Indian formats across many states (+ BH series);
* ~15 % of readings contain typical OCR mistakes (``O`` for ``0``, ``8`` for
  ``B`` ...) and separators, so the validator/cleanup code is exercised;
* vehicle classes follow a typical Indian toll-plaza mix;
* speeds follow a normal distribution so roughly 10-15 % are above 30 km/h.

:meth:`TrafficSimulator.render_frame` draws a 960x540 toll-lane scene. It uses
OpenCV if available, otherwise Pillow, so it runs with only numpy + Pillow.
"""

from __future__ import annotations

import base64
import hashlib
import io
import math
import random
import time
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from .config import VEHICLE_CLASSES
from .plate_validator import DIGIT_TO_LETTER

W, H = 960, 540

#: (class, probability) - typical toll plaza mix
CLASS_DISTRIBUTION: Tuple[Tuple[str, float], ...] = (
    ("car", 0.45),
    ("suv", 0.15),
    ("motorcycle", 0.15),
    ("truck", 0.10),
    ("bus", 0.07),
    ("auto_rickshaw", 0.06),
    ("emergency", 0.02),
)

#: Speed model: N(mean, sd) clipped to [min, max] km/h.  With mean 22 / sd 7
#: about 12-13 % of vehicles exceed the 30 km/h limit.
SPEED_MEAN, SPEED_SD, SPEED_MIN, SPEED_MAX = 22.0, 7.0, 5.0, 80.0

#: State codes weighted towards high-traffic states (heavier weight = more common).
STATE_WEIGHTS: Dict[str, int] = {
    "MH": 18, "KA": 10, "DL": 9, "GJ": 8, "TN": 8, "UP": 8, "RJ": 6, "TS": 5, "AP": 5,
    "HR": 5, "MP": 5, "KL": 4, "WB": 4, "PB": 3, "BR": 3, "OD": 2, "CG": 2, "JH": 2,
    "UK": 2, "GA": 2, "HP": 1, "JK": 1, "AS": 1, "CH": 1,
}
SERIES_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # I and O are not issued in series

#: digit -> look-alike letter, used to inject OCR noise into digit positions
_NOISE_DIGIT_TO_LETTER = {"0": "O", "1": "I", "5": "S", "8": "B", "2": "Z", "6": "G"}
#: letter -> look-alike digit, used to inject OCR noise into state-code letters
_NOISE_LETTER_TO_DIGIT = {"O": "0", "I": "1", "S": "5", "B": "8", "Z": "2", "G": "6"}

CLASS_SIZES = {  # nominal (width, height) at the bottom of the frame
    "car": (150, 190), "suv": (165, 215), "truck": (200, 300), "bus": (205, 320),
    "motorcycle": (60, 120), "auto_rickshaw": (100, 140), "emergency": (170, 230),
}
CLASS_RGB = {
    "car": (52, 120, 230), "suv": (30, 70, 160), "truck": (235, 140, 40), "bus": (240, 200, 40),
    "motorcycle": (200, 80, 200), "auto_rickshaw": (60, 200, 120), "emergency": (240, 240, 240),
}


# --------------------------------------------------------------------------- #
# Drawing backend: OpenCV first, Pillow fallback
# --------------------------------------------------------------------------- #
class _Canvas:
    """Minimal drawing API implemented with OpenCV or Pillow (colours are RGB)."""

    def __init__(self, w: int, h: int, bg=(30, 34, 40), prefer_cv2: bool = True):
        self.w, self.h = w, h
        self.cv2 = None
        if prefer_cv2:
            try:
                import cv2  # noqa: F401
                import numpy as np

                self.cv2 = cv2
                self.img = np.zeros((h, w, 3), dtype="uint8")
                self.img[:] = bg[::-1]
            except ImportError:
                self.cv2 = None
        if self.cv2 is None:
            from PIL import Image, ImageDraw

            self.img = Image.new("RGB", (w, h), bg)
            self.draw = ImageDraw.Draw(self.img)
            self._fonts: Dict[int, object] = {}

    @property
    def backend(self) -> str:
        return "opencv" if self.cv2 else "pillow"

    @staticmethod
    def _bgr(c):
        return (int(c[2]), int(c[1]), int(c[0]))

    def _font(self, size: int):
        from PIL import ImageFont

        if size not in self._fonts:
            font = None
            for name in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
                try:
                    font = ImageFont.truetype(name, size)
                    break
                except OSError:
                    continue
            if font is None:
                try:
                    font = ImageFont.load_default(size=size)
                except TypeError:  # Pillow < 10.1
                    font = ImageFont.load_default()
            self._fonts[size] = font
        return self._fonts[size]

    def poly(self, pts: Sequence[Tuple[float, float]], fill) -> None:
        if self.cv2:
            import numpy as np

            self.cv2.fillPoly(self.img, [np.array(pts, dtype="int32")], self._bgr(fill))
        else:
            self.draw.polygon([(int(x), int(y)) for x, y in pts], fill=tuple(fill))

    def rect(self, x1, y1, x2, y2, color, width: int = 0) -> None:
        """Filled rect if ``width == 0`` else outline."""
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        if self.cv2:
            self.cv2.rectangle(self.img, (x1, y1), (x2, y2), self._bgr(color), -1 if width == 0 else width)
        elif width == 0:
            self.draw.rectangle([x1, y1, x2, y2], fill=tuple(color))
        else:
            self.draw.rectangle([x1, y1, x2, y2], outline=tuple(color), width=width)

    def line(self, p1, p2, color, width: int = 2) -> None:
        if self.cv2:
            self.cv2.line(self.img, (int(p1[0]), int(p1[1])), (int(p2[0]), int(p2[1])), self._bgr(color), width, self.cv2.LINE_AA)
        else:
            self.draw.line([tuple(map(int, p1)), tuple(map(int, p2))], fill=tuple(color), width=width)

    def text_size(self, text: str, size: int) -> Tuple[int, int]:
        if self.cv2:
            (tw, th), _ = self.cv2.getTextSize(text, self.cv2.FONT_HERSHEY_SIMPLEX, size / 30.0, 1)
            return tw, th
        b = self.draw.textbbox((0, 0), text, font=self._font(size))
        return b[2] - b[0], b[3] - b[1]

    def text(self, x, y, text: str, color=(255, 255, 255), size: int = 14, bg=None, pad: int = 3) -> None:
        """Draw ``text`` with its top-left at (x, y); optional background box."""
        x, y = int(x), int(y)
        tw, th = self.text_size(text, size)
        if bg is not None:
            self.rect(x - pad, y - pad, x + tw + pad, y + th + pad + 1, bg)
        if self.cv2:
            self.cv2.putText(self.img, text, (x, y + th), self.cv2.FONT_HERSHEY_SIMPLEX, size / 30.0, self._bgr(color), 1 if size < 20 else 2, self.cv2.LINE_AA)
        else:
            self.draw.text((x, y - 1), text, fill=tuple(color), font=self._font(size))

    def to_jpeg(self, quality: int = 80) -> bytes:
        if self.cv2:
            ok, buf = self.cv2.imencode(".jpg", self.img, [int(self.cv2.IMWRITE_JPEG_QUALITY), quality])
            return buf.tobytes()
        out = io.BytesIO()
        self.img.save(out, format="JPEG", quality=quality)
        return out.getvalue()


# --------------------------------------------------------------------------- #
# Simulator
# --------------------------------------------------------------------------- #
class TrafficSimulator:
    """Generates synthetic detection events and camera frames."""

    def __init__(self, seed: Optional[int] = None, noise_rate: float = 0.15, include_images: bool = True, prefer_cv2: bool = True):
        self.rng = random.Random(seed)
        self.noise_rate = noise_rate
        self.include_images = include_images
        self.prefer_cv2 = prefer_cv2
        self._t0 = time.time()

    # ---------------- plates ----------------
    def random_plate(self, rng: Optional[random.Random] = None) -> str:
        """Random *valid* Indian plate (95 % standard, 5 % BH series)."""
        r = rng or self.rng
        if r.random() < 0.05:
            return f"{r.randint(21, 26):02d}BH{r.randint(1, 9999):04d}{''.join(r.choice(SERIES_LETTERS) for _ in range(r.choice((1, 2))))}"
        state = r.choices(list(STATE_WEIGHTS), weights=list(STATE_WEIGHTS.values()))[0]
        rto = str(r.randint(1, 50)).zfill(2) if r.random() < 0.85 else str(r.randint(1, 9))
        series = "".join(r.choice(SERIES_LETTERS) for _ in range(r.choices((0, 1, 2, 3), weights=(3, 20, 70, 7))[0]))
        return f"{state}{rto}{series}{r.randint(1, 9999):04d}"

    def add_ocr_noise(self, plate: str) -> str:
        """Return ``plate`` as an imperfect OCR engine might read it.

        Noise is injected only where :mod:`plate_validator` can undo it
        unambiguously (state-code letters, final 4 digits), plus random
        separators / lower case, so validation & cleanup are exercised.
        """
        r = self.rng
        chars = list(plate)
        is_bh = len(plate) >= 4 and plate[2:4] == "BH" and plate[:2].isdigit()
        digit_positions = list(range(4, 8)) if is_bh else list(range(len(plate) - 4, len(plate)))
        letter_positions = [] if is_bh else [0, 1]
        options = [i for i in digit_positions if chars[i] in _NOISE_DIGIT_TO_LETTER]
        options += [i for i in letter_positions if chars[i] in _NOISE_LETTER_TO_DIGIT]
        if options:
            i = r.choice(options)
            chars[i] = _NOISE_DIGIT_TO_LETTER.get(chars[i]) or _NOISE_LETTER_TO_DIGIT[chars[i]]
        noisy = "".join(chars)
        style = r.random()
        if style < 0.3 and not is_bh:
            noisy = f"{noisy[:2]}-{noisy[2:-4]}-{noisy[-4:]}"
        elif style < 0.5:
            noisy = f"{noisy[:2]} {noisy[2:-4]} {noisy[-4:]}"
        elif style < 0.6:
            noisy = noisy.lower()
        return noisy

    # ---------------- events ----------------
    def random_class(self) -> str:
        """Sample a vehicle class from :data:`CLASS_DISTRIBUTION`."""
        names, probs = zip(*CLASS_DISTRIBUTION)
        return self.rng.choices(names, weights=probs)[0]

    def random_speed(self, vehicle_class: str = "car") -> float:
        """Sample a speed (km/h) from a clipped normal distribution."""
        mean = SPEED_MEAN - (4 if vehicle_class in ("truck", "bus") else 0) + (6 if vehicle_class == "emergency" else 0)
        s = self.rng.gauss(mean, SPEED_SD)
        return round(min(max(s, SPEED_MIN), SPEED_MAX), 1)

    def generate_event(self, camera_code: str, known_plates: Optional[Sequence[str]] = None, timestamp: Optional[datetime] = None) -> Dict:
        """One detection event, shaped exactly like the ``POST /detections/event`` body.

        80 % of the time a plate is chosen from ``known_plates`` (registered
        vehicles, so the toll is actually charged); otherwise a random valid
        plate (an unregistered vehicle).
        """
        r = self.rng
        if known_plates and r.random() < 0.8:
            plate = str(r.choice(list(known_plates))).upper().replace(" ", "").replace("-", "")
        else:
            plate = self.random_plate()
        noisy = r.random() < self.noise_rate
        raw = self.add_ocr_noise(plate) if noisy else plate
        vclass = self.random_class()
        plate_conf = r.uniform(0.55, 0.85) if noisy else r.uniform(0.82, 0.98)
        event = {
            "camera_code": camera_code,
            "vehicle_number_raw": raw,
            "vehicle_class": vclass,
            "confidence": round(r.uniform(0.78, 0.98), 3),
            "plate_confidence": round(plate_conf, 3),
            "speed_kmph": self.random_speed(vclass),
            "timestamp": (timestamp or datetime.now()).isoformat(timespec="seconds"),
            "plate_image_b64": None,
            "vehicle_image_b64": None,
        }
        if self.include_images:
            try:
                event["plate_image_b64"] = base64.b64encode(self.render_plate(raw.upper())).decode("ascii")
                event["vehicle_image_b64"] = base64.b64encode(self.render_vehicle(vclass, raw.upper(), event["speed_kmph"])).decode("ascii")
            except Exception:  # images are optional - never fail an event for them
                pass
        return event

    # ---------------- images ----------------
    def render_plate(self, text: str) -> bytes:
        """Small JPEG of a white Indian plate (with IND strip) showing ``text``."""
        c = _Canvas(240, 60, bg=(250, 250, 250), prefer_cv2=self.prefer_cv2)
        c.rect(0, 0, 239, 59, (20, 20, 20), width=3)
        c.rect(4, 4, 26, 55, (30, 60, 160))
        c.text(6, 36, "IND", (255, 255, 255), size=10)
        size = 26
        tw, th = c.text_size(text, size)
        c.text(30 + max(0, (205 - tw) // 2), (60 - th) // 2, text, (10, 10, 10), size=size)
        return c.to_jpeg(85)

    def render_vehicle(self, vehicle_class: str, plate: str, speed: float) -> bytes:
        """Small JPEG 'crop' of a vehicle for the evidence thumbnail."""
        c = _Canvas(240, 180, bg=(70, 72, 78), prefer_cv2=self.prefer_cv2)
        self._draw_vehicle(c, 120, 95, 1.0, vehicle_class, plate, speed, 30.0, label=False, size_scale=0.75)
        c.text(6, 6, f"{vehicle_class.upper()}  {speed:.0f} km/h", (255, 255, 255), size=12, bg=(20, 20, 20))
        return c.to_jpeg(80)

    # ---------------- scene geometry ----------------
    @staticmethod
    def _road_x(lane_frac: float, y: float) -> float:
        """x coordinate for a horizontal road fraction (0=left edge,1=right edge) at row y (perspective)."""
        top_y, top_l, top_r = 70, 330, 630
        bot_l, bot_r = 20, 940
        k = (y - top_y) / (H - top_y)
        left = top_l + (bot_l - top_l) * k
        right = top_r + (bot_r - top_r) * k
        return left + (right - left) * lane_frac

    @staticmethod
    def _scale(y: float) -> float:
        """Perspective scale factor at row y (small far away, 1.0 at the bottom)."""
        return 0.3 + 0.7 * max(0.0, min(1.0, (y - 70) / (H - 70)))

    def _draw_vehicle(self, c: _Canvas, cx: float, cy: float, scale: float, vclass: str, plate: str, speed: Optional[float], limit: float, label: bool = True, conf: float = 0.9, track_id: Optional[int] = None, size_scale: float = 1.0) -> Tuple[int, int, int, int]:
        """Draw a stylised top-down vehicle centred at (cx, cy); returns its bbox."""
        bw, bh = CLASS_SIZES.get(vclass, CLASS_SIZES["car"])
        w, h = bw * scale * size_scale, bh * scale * size_scale
        x1, y1, x2, y2 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
        body = CLASS_RGB.get(vclass, (120, 120, 120))
        c.rect(x1 + 4, y1 + 6, x2 + 4, y2 + 6, (25, 25, 28))  # shadow
        c.rect(x1, y1, x2, y2, body)
        # windscreen + roof
        c.rect(x1 + w * 0.12, y1 + h * 0.62, x2 - w * 0.12, y1 + h * 0.78, (40, 50, 70))
        c.rect(x1 + w * 0.15, y1 + h * 0.2, x2 - w * 0.15, y1 + h * 0.55, tuple(max(0, v - 35) for v in body))
        if vclass == "emergency":
            c.rect(x1 + w * 0.2, y1 + h * 0.08, cx, y1 + h * 0.16, (230, 30, 30))
            c.rect(cx, y1 + h * 0.08, x2 - w * 0.2, y1 + h * 0.16, (30, 80, 240))
            c.rect(x1 + w * 0.1, y1 + h * 0.4, x2 - w * 0.1, y1 + h * 0.46, (230, 30, 30))
        # number plate at the front (bottom, facing camera)
        pw, ph = max(w * 0.55, 30), max(h * 0.09, 9)
        c.rect(cx - pw / 2, y2 - ph - 3, cx + pw / 2, y2 - 3, (250, 250, 250))
        if ph >= 12:
            fs = max(8, int(ph * 0.75))
            tw, th = c.text_size(plate, fs)
            c.text(cx - tw / 2, y2 - 3 - ph / 2 - th / 2, plate, (10, 10, 10), size=fs)
        if label:
            over = speed is not None and speed > limit
            col = (230, 40, 40) if over else (40, 200, 90)
            c.rect(x1 - 3, y1 - 3, x2 + 3, y2 + 3, col, width=2)
            head = (f"#{track_id} " if track_id is not None else "") + f"{vclass} {conf:.2f}"
            c.text(x1, y1 - 20, head, (255, 255, 255), size=13, bg=col)
            if speed is not None:
                c.text(x1, y2 + 9, f"{plate}  {speed:.1f} km/h" + ("  OVERSPEED" if over else ""), (255, 255, 255), size=12, bg=(200, 30, 30) if over else (30, 30, 30))
        return int(x1), int(y1), int(x2), int(y2)

    def _auto_traffic(self, now: float) -> List[Dict]:
        """Deterministic, time-animated vehicles (one stream per lane)."""
        vehicles: List[Dict] = []
        lanes = (1 / 6, 3 / 6, 5 / 6)
        travel = H + 260  # pixels per cycle (enter above the gantry, leave below)
        for li, lane in enumerate(lanes):
            for k in range(2):  # two vehicles per lane, half a cycle apart
                period = 6.0 + li * 1.3
                phase = (now / period + k * 0.5 + li * 0.21)
                cycle = int(math.floor(phase))
                frac = phase - cycle
                y = -130 + frac * travel
                seed = int(hashlib.md5(f"{li}-{k}-{cycle}".encode()).hexdigest()[:8], 16)
                r = random.Random(seed)
                names, probs = zip(*CLASS_DISTRIBUTION)
                vclass = r.choices(names, weights=probs)[0]
                speed = round(min(max(r.gauss(SPEED_MEAN, SPEED_SD), SPEED_MIN), SPEED_MAX), 1)
                vehicles.append({"lane": lane, "y": y, "class_name": vclass, "plate": self.random_plate(r), "speed": speed, "confidence": round(r.uniform(0.8, 0.97), 2), "track_id": (seed % 900) + 100})
        return vehicles

    def render_frame(self, camera_code: str, detections: Optional[List[Dict]] = None, speed_limit: float = 30.0, line1_frac: float = 0.45, line2_frac: float = 0.75, now: Optional[float] = None) -> bytes:
        """Render one 960x540 JPEG of a synthetic toll lane.

        ``detections`` (optional) - list of dicts with ``class_name``, ``plate``
        / ``vehicle_number_raw``, ``speed``/``speed_kmph`` and optional ``bbox``.
        Without a bbox they are placed on lanes and animated by time. If
        ``detections`` is None, ambient animated traffic is generated. Calling
        repeatedly produces moving vehicles because positions depend on time.
        """
        now = time.time() if now is None else now
        c = _Canvas(W, H, bg=(46, 90, 52), prefer_cv2=self.prefer_cv2)
        # sky/backdrop + verges
        c.rect(0, 0, W, 70, (28, 36, 52))
        # road (perspective trapezoid)
        c.poly([(self._road_x(0, 70), 70), (self._road_x(1, 70), 70), (self._road_x(1, H), H), (self._road_x(0, H), H)], (70, 72, 78))
        # road edges + dashed lane separators (animated dashes)
        c.line((self._road_x(0, 70), 70), (self._road_x(0, H), H), (235, 235, 235), 3)
        c.line((self._road_x(1, 70), 70), (self._road_x(1, H), H), (235, 235, 235), 3)
        offset = (now * 120) % 60
        for lane_edge in (1 / 3, 2 / 3):
            y = 70 + offset - 60
            while y < H:
                ya, yb = max(70, y), min(H, y + 30)
                if yb > ya:
                    c.line((self._road_x(lane_edge, ya), ya), (self._road_x(lane_edge, yb), yb), (225, 225, 210), 2)
                y += 60
        # virtual speed lines
        l1, l2 = int(line1_frac * H), int(line2_frac * H)
        for ly, col, name in ((l1, (255, 215, 0), "LINE 1"), (l2, (0, 200, 230), "LINE 2")):
            c.line((self._road_x(0, ly) - 10, ly), (self._road_x(1, ly) + 10, ly), col, 2)
            c.text(self._road_x(1, ly) + 14, ly - 8, name, (20, 20, 20), size=12, bg=col)
        c.text(self._road_x(0, l2) - 2, (l1 + l2) // 2 - 8, "10 m", (255, 255, 255), size=12, bg=(40, 40, 40))
        # overhead ANPR gantry (drawn before vehicles so their labels stay readable)
        c.rect(self._road_x(0, 95) - 30, 82, self._road_x(1, 95) + 30, 100, (150, 155, 165))
        c.rect(self._road_x(0, 95) - 30, 82, self._road_x(0, 95) - 18, 150, (120, 125, 135))
        c.rect(self._road_x(1, 95) + 18, 82, self._road_x(1, 95) + 30, 150, (120, 125, 135))
        for lane in (1 / 6, 3 / 6, 5 / 6):
            gx = self._road_x(lane, 95)
            c.rect(gx - 9, 100, gx + 9, 110, (30, 30, 30))
            c.rect(gx - 3, 110, gx + 3, 114, (220, 30, 30))
        c.text(self._road_x(0.5, 90) - 70, 84, "TOLLVISION ANPR GANTRY", (20, 20, 20), size=11)
        # vehicles (far ones first so near ones overlap them)
        if detections is None:
            vehicles = self._auto_traffic(now)
        else:
            vehicles = []
            lanes = (1 / 6, 3 / 6, 5 / 6)
            for i, d in enumerate(detections):
                v = {
                    "class_name": d.get("class_name") or d.get("vehicle_class") or "car",
                    "plate": (d.get("plate") or d.get("vehicle_number_raw") or "").upper(),
                    "speed": d.get("speed", d.get("speed_kmph")),
                    "confidence": d.get("confidence", 0.9),
                    "track_id": d.get("track_id", i + 1),
                }
                if d.get("bbox"):
                    x1, y1, x2, y2 = d["bbox"]
                    v.update(cx=(x1 + x2) / 2, y=(y1 + y2) / 2)
                else:
                    v.update(lane=lanes[i % 3], y=-130 + (((now / 6.0) + i * 0.37) % 1.0) * (H + 260))
                vehicles.append(v)
        count = 0
        for v in sorted(vehicles, key=lambda v: v["y"]):
            y = v["y"]
            cx = v.get("cx", self._road_x(v.get("lane", 0.5), max(70, y)))
            if -200 < y < H + 200:
                self._draw_vehicle(c, cx, y, self._scale(y), v["class_name"], v["plate"], v["speed"], speed_limit, conf=v["confidence"], track_id=v.get("track_id"))
                count += 1 if 0 <= y <= H else 0
        # HUD
        ts = datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S")
        c.rect(0, 0, W, 30, (15, 18, 24))
        c.text(10, 8, f"{camera_code}  |  {ts}  |  Vehicles: {count}  |  Limit: {speed_limit:.0f} km/h", (240, 240, 240), size=14)
        c.text(W - 118, 6, "SIMULATION", (255, 255, 255), size=14, bg=(200, 40, 40))
        c.text(10, H - 24, f"render: {c.backend}", (200, 200, 200), size=11, bg=(20, 20, 20))
        return c.to_jpeg(80)


__all__ = ["TrafficSimulator", "CLASS_DISTRIBUTION", "VEHICLE_CLASSES", "DIGIT_TO_LETTER"]
