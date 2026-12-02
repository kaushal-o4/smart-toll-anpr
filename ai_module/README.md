# TollVision AI Module (`ai_module`)

Computer-vision half of **AI-Based Smart Barrier-Free Toll Collection and Speed
Enforcement System Using ANPR**. It watches a toll lane, detects and tracks
vehicles, measures their speed, reads their number plates and sends one
**detection event** per vehicle to the backend (`POST /api/v1/detections/event`).

![Sample simulated frame](sample_frame.jpg)

## Two modes

| Mode | When | What happens |
|---|---|---|
| `yolov8` | `ultralytics`, `easyocr`, `opencv-python` import OK (Python 3.10-3.12) | Real pipeline on webcam / video / images |
| `simulation` | Heavy libraries missing (e.g. Python 3.15, no PyTorch) | Realistic synthetic events + synthetic camera frames |

`ANPRPipeline(mode="auto")` picks automatically; `pipeline.mode` tells you which one is active.

## Pipeline

```
frame ─► YOLOv8n (COCO: car/motorcycle/bus/truck) ─► CentroidTracker (stable IDs)
      ─► SpeedEstimator (two virtual lines, 10 m apart)
      ─► when a vehicle crosses its 2nd line (once per vehicle):
           vehicle crop ─► PlateDetector (YOLO plate model | OpenCV morphology)
                        ─► PlateReader (CLAHE + Otsu + EasyOCR, A-Z0-9)
                        ─► plate_validator (cleanup, O↔0 I↔1 S↔5 B↔8 Z↔2 G↔6, regex, state code)
                        ─► VehicleClassifier (car/suv/truck/bus/motorcycle/auto_rickshaw/emergency)
                        ─► event dict ─► TollApiClient (X-API-Key, retries, offline queue)
      ─► annotator (boxes, plate, speed in red if > limit, lines, FPS, count)
```

| File | Purpose |
|---|---|
| `config.py` | `AIConfig` dataclass: line positions, distance (10 m), speed limit (30), thresholds, COCO→project class map, heuristic thresholds, optional custom model paths |
| `detector.py` | `VehicleDetector` – lazy YOLOv8 wrapper → `[{bbox, class_name, confidence}]` |
| `tracker.py` | `CentroidTracker` – greedy IoU + centroid matching, stable IDs (numpy only) |
| `speed_estimator.py` | Two-line speed `D / Δt × 3.6` with interpolated crossing time; instantaneous & average speed via pixels-per-metre |
| `plate_detector.py` | Plate localisation: YOLO plate weights or blackhat → Sobel → close → Otsu → contours (aspect 2-6) |
| `plate_reader.py` | EasyOCR with grayscale / upscale / bilateral / CLAHE / Otsu preprocessing → `(text, conf)` |
| `plate_validator.py` | Pure-Python cleanup + positional OCR fixes + regex (standard & BH) + state codes |
| `classifier.py` | COCO class + heuristics → 7 project classes (SUV by size/aspect, auto by small+tall, emergency by red/blue beacon pixels) |
| `annotator.py` | Draws all overlays on frames |
| `pipeline.py` | `ANPRPipeline.process_frame()` / `.process_image()` / `.simulate_event()` |
| `simulator.py` | `TrafficSimulator.generate_event()` / `.render_frame()` (OpenCV or Pillow) |
| `api_client.py` | `TollApiClient` – POST with `X-API-Key`, retry, circuit breaker, offline queue |
| `run.py` | CLI main loop |
| `evaluate.py` | OCR accuracy / char accuracy / latency table for the report |

## Install

```bash
# simulation only (any Python, incl. 3.15)
pip install -r ai_module/requirements-lite.txt

# full CV stack (Python 3.10-3.12)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r ai_module/requirements.txt
```

`yolov8n.pt` and EasyOCR weights download automatically on first use. For better
plate localisation put a plate-detector YOLO model (e.g. `license_plate_detector.pt`)
next to the repo and set `AIConfig(plate_model_path="license_plate_detector.pt")`.

## Run (from the repo root)

```bash
# simulation: one event per 3 s to the backend
python -m ai_module.run --source sim --camera CAM-01 --api http://localhost:8000/api/v1 --interval 3

# prefer registered plates in simulation (80 % of events)
python -m ai_module.run --source sim --known-plates MH12AB1234,KA01MJ4567

# webcam / video file with live window (needs full stack, else falls back to simulation)
python -m ai_module.run --source webcam --camera CAM-02 --show
python -m ai_module.run --source traffic.mp4 --camera CAM-03 --show

# print only, don't POST; stop after 10 s
python -m ai_module.run --source sim --no-send --duration 10
```

Environment variables: `AI_API_KEY` (default `tollvision-dev-ai-key`),
`TOLLVISION_API`, `SPEED_LIMIT_KMPH`, `AI_QUEUE_FILE` (persist offline queue to a JSON-lines file).

If the backend is down the agent logs a warning, **queues** events and re-sends
them in order once the backend is reachable – it never crashes.

## Using it from the backend

```python
from ai_module.pipeline import ANPRPipeline
from ai_module.simulator import TrafficSimulator
from ai_module.plate_validator import validate_plate

pipe = ANPRPipeline(mode="auto")            # pipe.mode -> "yolov8" | "simulation"
events = pipe.process_image(jpeg_bytes, "CAM-01")   # POST /detections/upload
ev = TrafficSimulator().generate_event("CAM-01", known_plates=[...])  # POST /detections/simulate
jpeg = TrafficSimulator().render_frame("CAM-01")    # /cameras/{id}/snapshot & MJPEG stream
validate_plate("mh-12 ab 12O4")  # {'normalized': 'MH12AB1204', 'is_valid': True, ...}
```

Event shape (exactly the `POST /detections/event` body):

```json
{"camera_code": "CAM-01", "vehicle_number_raw": "MH 12 AB 12O4", "vehicle_class": "car",
 "confidence": 0.91, "plate_confidence": 0.74, "speed_kmph": 34.6,
 "timestamp": "2026-12-02T18:53:16", "plate_image_b64": "<base64 jpeg>|null", "vehicle_image_b64": "<base64 jpeg>|null"}
```

`timestamp` is local time without a UTC offset. `speed_kmph` is `0.0` for still images in
`yolov8` mode (a single photo has no motion).

## Speed maths (viva)

Two lines `D = 10 m` apart. Centroid crosses line 1 at `t1`, line 2 at `t2`:
`v = D / (t2 − t1) × 3.6 km/h` – e.g. 10 m in 1.2 s = **30 km/h**. The crossing time
is linearly interpolated between the two frames on either side of the line, so a
3 fps camera is as accurate as a 30 fps one for constant-speed vehicles.

## Tests & evaluation

```bash
python -m pytest ai_module/tests -q
python -m ai_module.evaluate --simulate 2000              # synthetic OCR noise
python -m ai_module.evaluate --images data/plates --labels data/plates/labels.csv   # real images
```

Simulated evaluation (2000 plates, 50 % with OCR noise):

| Stage | Samples | Exact match (%) | Char acc (%) | Valid format (%) | Avg latency (ms) |
|---|---:|---:|---:|---:|---:|
| OCR text (cleaned only) | 2000 | 47.7 | 94.57 | 47.7 | 0.002 |
| After positional correction | 2000 | 100.0 | 100.0 | 100.0 | 0.013 |

(Synthetic noise is restricted to correctable positions, so the 100 % shows the
correction logic works; real-image accuracy must be measured with real data.)
