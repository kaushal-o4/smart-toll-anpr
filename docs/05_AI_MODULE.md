# AI / Computer Vision Module

Package: `ai_module` &nbsp;|&nbsp; CLI: `python -m ai_module.run --source <video|webcam|sim> --camera CAM-01 --api http://localhost:8000/api/v1`

The AI module turns raw video into **detection events** — `(camera, plate, vehicle class, speed, confidences, images)` — and sends them to the backend, which applies the business rules. It deliberately contains *no* tariff or fine logic.

---

## 1. Pipeline Overview

```mermaid
flowchart LR
  A[Frame source<br/>video / webcam / RTSP / simulator] --> B[Pre-process<br/>resize, ROI]
  B --> C[YOLOv8 vehicle detection]
  C --> D[Class mapping<br/>COCO → tariff class]
  D --> E[Centroid tracker<br/>persistent IDs]
  E --> F[Speed estimator<br/>line 1 → line 2]
  E --> G[Plate localisation]
  G --> H[OCR pre-processing]
  H --> I[EasyOCR]
  I --> J[Plate cleanup +<br/>regex + voting]
  F & J --> K[Event builder]
  K --> L[POST /detections/event]
  K --> M[Annotated frame<br/>→ MJPEG stream]
```

Per frame cost is dominated by YOLO inference; OCR is run only on tracked vehicles inside the plate-reading zone (and at most every *k* frames per track), which keeps CPU usage manageable.

---

## 2. Vehicle Detection with YOLOv8

### 2.1 YOLO in simple terms
Classic detectors (R-CNN family) first *propose* regions and then *classify* each — two stages, slow. **YOLO** ("You Only Look Once", Redmon et al., CVPR 2016) treats detection as a **single regression problem**: one forward pass of a convolutional network over the whole image directly predicts bounding boxes and class probabilities. That is why it runs in real time.

### 2.2 YOLOv8 architecture (Ultralytics, 2023)

```mermaid
flowchart LR
  IN[Input 640×640×3] --> BB[Backbone<br/>CSPDarknet with C2f blocks<br/>+ SPPF]
  BB -- P3 80×80 --> NK[Neck<br/>PAN-FPN<br/>top-down + bottom-up fusion]
  BB -- P4 40×40 --> NK
  BB -- P5 20×20 --> NK
  NK --> H1[Decoupled head<br/>small objects]
  NK --> H2[Decoupled head<br/>medium]
  NK --> H3[Decoupled head<br/>large]
  H1 & H2 & H3 --> NMS[Confidence filter + NMS] --> OUT[Boxes, classes, scores]
```

| Part | What it does | Why it matters for toll plazas |
|---|---|---|
| **Backbone** (CSP-Darknet, C2f modules) | Extracts features — edges → textures → parts → objects. C2f = cross-stage partial block with more gradient paths, cheaper than YOLOv5's C3. | Good features at low compute → real-time on edge PCs. |
| **SPPF** (Spatial Pyramid Pooling – Fast) | Pools at several receptive-field sizes. | Handles both close trucks and distant bikes. |
| **Neck** (PAN-FPN) | Fuses deep semantic features with shallow high-resolution ones. | Small objects (two-wheelers) stay detectable. |
| **Head** (anchor-free, decoupled) | Separate branches for classification and box regression; predicts box centre/size directly instead of offsets from preset anchors. | No anchor tuning for Indian vehicle shapes; fewer hyper-parameters. |
| **Loss** | Classification: BCE; box: CIoU + Distribution Focal Loss. Task-aligned assigner picks positive samples. | Tighter boxes → better plate crops. |
| **NMS** | Removes overlapping duplicate boxes (IoU threshold ≈ 0.45–0.7). | One box per vehicle. |

Model variants n/s/m/l/x trade speed for accuracy. TollVision uses **`yolov8n.pt`** (nano, ~3.2 M parameters, COCO mAP50-95 ≈ 37.3 as reported by Ultralytics) by default — configurable to `yolov8s.pt` when a GPU is available.

### 2.3 COCO class mapping
The pre-trained model knows the 80 COCO classes. Relevant ones:

| COCO id | COCO name | Used as |
|---|---|---|
| 2 | car | `car` (→ CAR or SUV by heuristic) |
| 3 | motorcycle | `motorcycle` (→ BIKE) |
| 5 | bus | `bus` (→ BUS, or EMERGENCY by heuristic) |
| 7 | truck | `truck` (→ TRUCK, or AUTO_RICKSHAW / SUV by heuristic) |
| 1 | bicycle | ignored (not tolled) |
| 0 | person | ignored |

Detections with confidence < 0.35–0.4 (configurable) are dropped.

### 2.4 Vehicle classification heuristics (COCO → Indian tariff class)
COCO has no *SUV*, *auto-rickshaw* or *ambulance* class, so `ai_module/classifier.py` (`VehicleClassifier.classify`) refines the base class using box geometry normalised by frame area (resolution independent) and a colour cue. Thresholds live in `ai_module/config.py` (`AIConfig`):

| Rule (in order) | Output |
|---|---|
| A custom model (optional weights) already said `auto_rickshaw` / `emergency` | kept as is |
| `car`/`bus`/`truck` whose top region has ≥ 4 % saturated red+blue pixels (`emergency_light_fraction`, beacon lights) | EMERGENCY (exempt) |
| `car` with area ≤ 2 % of frame (`auto_max_area_fraction`) **and** height/width ≥ 1.0 (narrow, tall 3-wheeler) | AUTO_RICKSHAW |
| `car` with area ≥ 4.5 % of frame (`suv_area_fraction`) **or** height/width ≥ 0.85 (`suv_aspect_ratio`, boxy body) | SUV |
| `car` otherwise | CAR |
| `motorcycle` whose box is wider than tall and not tiny (3-wheeler seen head-on) | AUTO_RICKSHAW |
| `motorcycle` otherwise | BIKE (exempt) |
| `bus` / `truck` | BUS / TRUCK |

Optional custom YOLO weights for plates, autos and emergency vehicles can be plugged in via `plate_model_path`, `auto_rickshaw_model_path`, `emergency_model_path`.

The output string (`car`, `suv`, `truck`, `bus`, `motorcycle`, `auto_rickshaw`, `emergency`) is sent to the backend, which maps it to `vehicle_types.code`. If the vehicle is registered, the backend compares the class with the registration — a mismatch raises a `DUPLICATE_PLATE` (suspected cloned plate) violation.

**Better approach (future work):** fine-tune YOLOv8 on an Indian traffic dataset (e.g. IDD — India Driving Dataset) with explicit `auto_rickshaw`, `suv`, `ambulance` classes.

---

## 3. Number-Plate Localisation

Implemented in `ai_module/plate_detector.py` (`PlateDetector`). Two strategies, in order of preference:

1. **Plate detector model** — if a plate-specific YOLO weight file is configured, run it on the vehicle crop.
2. **Classical CV fallback** (default) on the lower 40–60 % of the vehicle crop:
   - grayscale → bilateral filter (removes noise, keeps edges) → Canny edges / Sobel-x (plates have strong vertical strokes)
   - morphological closing with a wide rectangular kernel → joins characters into a blob
   - `cv2.findContours` → keep contours whose bounding rectangle satisfies:
     - aspect ratio *w/h* ∈ [2, 6] (Indian single-line HSRP ≈ 500×120 mm → ≈ 4.2)
     - area between 0.5 % and 25 % of the vehicle crop
     - high edge density inside
   - score = closeness of aspect to ~4 + position low in the crop + reasonable size; choose the best-scoring candidate; if none, pass the whole lower region to OCR (EasyOCR's own text detector will find text).

---

## 4. OCR with EasyOCR

### 4.1 How EasyOCR works
EasyOCR (JaidedAI) is a two-stage deep-learning OCR:
1. **Text detection — CRAFT** (Baek et al., CVPR 2019): a VGG-16-based fully-convolutional network predicts, for every pixel, a *region score* (is this the centre of a character?) and an *affinity score* (is this between two characters of the same word?). Thresholding and grouping these maps yields word boxes — robust to curved/irregular scene text.
2. **Text recognition — CRNN**: a CNN feature extractor (ResNet/VGG) → BiLSTM sequence model → **CTC** (Connectionist Temporal Classification) decoder that outputs a character string without needing per-character segmentation.

We call `reader.readtext(img, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", detail=1)` — the allow-list prevents punctuation/lower-case output. Results with multiple boxes (two-line plates) are sorted top-to-bottom, left-to-right and concatenated.

### 4.2 Pre-processing before OCR
| Step | Purpose |
|---|---|
| Upscale crop to ≥ 64 px height (`INTER_CUBIC`) | OCR accuracy collapses on tiny text |
| Grayscale | Remove colour noise; plates are high-contrast |
| Bilateral filter (d=11, σColor=17, σSpace=17) | Denoise while preserving character edges |
| CLAHE (clipLimit 2.0, 8×8 tiles) | Handles shadows, headlight glare, uneven lighting |
| Otsu threshold (binary copy) | Clean binary characters for low-contrast plates; OCR is tried on both enhanced and binary versions and the more confident reading kept |
| Deskew (min-area-rect angle) | Corrects small rotation |

### 4.3 Plate cleanup and validation (`ai_module/plate_validator.py`)
Raw OCR such as `"MH 12-AB 1Z34"` is normalised:

1. Uppercase; remove spaces, hyphens, dots, `IND` prefix.
2. **Position-aware confusion correction** — the Indian format has fixed letter/digit positions:

```
  M H  1 2  A B  1 2 3 4
  └L┘  └D┘  └L┘  └─D─┘          L = letter slot, D = digit slot
```

| In a **digit** slot | In a **letter** slot |
|---|---|
| O → 0, Q → 0, D → 0 | 0 → O |
| I → 1, L → 1 | 1 → I |
| S → 5 | 5 → S |
| B → 8 | 8 → B |
| Z → 2, G → 6 (optional) | 2 → Z, 6 → G (optional) |

   (Contract-mandated pairs: O↔0, I↔1, S↔5, B↔8.)
3. Regex validation:
   - Standard: `^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$` — e.g. `MH12AB1234`, `DL3CAF0001`, `KA051234`
   - BH-series: `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$` — e.g. `22BH1234AB`
4. **Temporal voting** — the same track is read in several frames; the most frequent valid string (weighted by OCR confidence) is chosen. This one trick removes most single-frame misreads.

Worked example: OCR → `"KA O5 MN 432I"` → strip → `KAO5MN432I` → slot 3 is a digit: `O→0`; last block digits: `I→1` → `KA05MN4321` ✔ matches regex.

The backend repeats normalisation + validation (defence in depth), so even simulation or third-party events are validated server-side.

---

## 5. Multi-Object Tracking — Centroid + IoU Tracker (`ai_module/tracker.py`)

Speed requires knowing that the car at line 1 is the *same* car at line 2, and "one toll event per vehicle" requires a stable ID.

Algorithm (per frame, numpy only):
1. For every (existing track, new detection) pair compute a cost: `1 − IoU` if IoU ≥ 0.3 (`tracker_iou_threshold`); otherwise the normalised centroid distance if the distance ≤ 80 px (`tracker_max_distance`); otherwise "impossible".
2. Greedy assignment — take the lowest-cost pairs first, each track/detection used once.
3. Unmatched detections start new tracks with a fresh incremental ID.
4. Unmatched tracks increment `missed`; after 15 frames (`tracker_max_missed`) they are deleted.

Complexity O(n·m) per frame — trivial for ≤ 20 vehicles. Full trackers (SORT/DeepSORT/ByteTrack) add Kalman motion models and appearance features; for a fixed toll-lane camera with slow vehicles, IoU + centroid matching is accurate enough and easy to explain. Upgrade path: ByteTrack/BoT-SORT via Ultralytics `model.track()`.

## 6. Speed Estimation — Two Virtual Lines

### 6.1 Principle
Two horizontal lines are drawn across the lane in image coordinates (`y = L1`, `y = L2`) corresponding to two marks on the road separated by a **measured real-world distance *d*** (metres). For each track we record the timestamp when its centroid (or bottom edge — better, as it touches the road) crosses each line.

```mermaid
flowchart TB
  subgraph Road["Camera view (top = far, bottom = near)"]
    direction TB
    L1["━━━━━━━ Line 1 (y = 300 px) — t₁ recorded ━━━━━━━"]
    GAP["↕  d = 10 m measured on the road"]
    L2["━━━━━━━ Line 2 (y = 620 px) — t₂ recorded ━━━━━━━"]
    L1 --- GAP --- L2
  end
```

$$
v_{m/s} = \frac{d}{\Delta t},\qquad \Delta t = t_2 - t_1,\qquad v_{km/h} = \frac{d}{\Delta t}\times 3.6
$$

Timestamps come from **frame index ÷ FPS** for recorded video (exact, independent of processing speed), or from the capture clock for live streams.

**Crossing detection with interpolation** (`ai_module/speed_estimator.py`): between consecutive centroid positions `prev_y` and `cur_y`, line *L* is crossed when `(prev_y − L)` and `(cur_y − L)` have opposite signs. The exact crossing instant is **linearly interpolated** between the two frame timestamps, which removes most of the one-frame (33 ms at 30 fps) quantisation error. Either line may be crossed first, so both traffic directions work. Line positions are configured as fractions of frame height (`line1_y = 0.45`, `line2_y = 0.75`) and the road distance as `line_distance_m = 10.0`.

An *instantaneous* speed (pixel displacement ÷ pixels-per-metre ÷ frame interval) is also computed for the on-screen overlay only; it is noisier (perspective, jitter) and is not used for fines.

### 6.2 Worked example
- Distance between lines *d* = **10 m**
- Vehicle crosses line 1 at frame 1 200, line 2 at frame 1 227, video at **30 fps**
- Δt = (1227 − 1200) / 30 = 27 / 30 = **0.9 s**
- v = 10 / 0.9 = 11.11 m/s → 11.11 × 3.6 = **40.0 km/h**

With the default limit of **30 km/h**, this is 10 km/h over:
fine = 500 + 100 × (40 − 30) = **₹1 500** (cap ₹5 000). For a CAR: toll 65 + GST 11.70 + fine 1 500 = **₹1 576.70** total for that pass.

A second example: Δt = 0.78 s → v = 10/0.78 × 3.6 = 46.15 km/h → excess 16.15 is rounded **up** to 17 km/h by the backend → fine = 500 + 100 × 17 = **₹2 200** (MEDIUM severity; > 20 km/h over is HIGH).

### 6.3 Calibration procedure
1. Mark two lines on the road with paint/cones; measure *d* with a measuring tape (accuracy ±2 cm). Typical *d* = 8–15 m.
2. Freeze a frame and click the two lines (or edit `line1_y`, `line2_y` in config).
3. Drive a test vehicle at known speeds (GPS speedometer app / cruise control) at 20, 30, 40, 50 km/h, 5 runs each.
4. Compute measured/true ratio; if a consistent bias exists, set a correction factor *k* (v = k · d/Δt · 3.6).
5. For angled cameras, the lines must be perpendicular to the lane *on the road*, not on the image; a homography (4 road points → bird's-eye view) gives a more general solution.

### 6.4 Error analysis
Quantisation error from frame rate: without interpolation Δt is known only to ±1 frame (1/30 s = 0.033 s).
For Δt = 0.9 s → relative error ≈ 0.033/0.9 ≈ **3.7 %** → ±1.5 km/h at 40 km/h. Linear interpolation of the crossing instant reduces this substantially (residual error then comes mainly from box jitter and calibration).
Hence: **longer *d*, higher FPS → lower error.** At 60 fps and *d* = 15 m, error at 40 km/h falls to ~1.2 %. For enforcement, a tolerance (e.g. fine only if v > limit + 2 km/h) is recommended — configurable in future.

### 6.5 Factors affecting accuracy
| Factor | Effect | Mitigation |
|---|---|---|
| Frame rate / dropped frames | Δt quantisation | Use frame index ÷ FPS; ≥ 30 fps |
| Inaccurate *d* | Proportional error | Tape-measure, re-calibrate |
| Perspective (centroid vs road contact) | Tall vehicles' centroid moves differently | Use bottom-centre of box |
| Box jitter | ±few px → small Δt error | Crossing time interpolated between frames |
| Tracking ID switch | Wrong pairing, absurd speed | Reject v > 200 km/h or Δt < 0.1 s |
| Lane change between lines | Path longer than *d* | Lines spanning full width, short *d* |

---

## 7. Simulation Mode

**Why:** PyTorch (needed by ultralytics and easyocr) ships wheels only for specific Python versions; on newer interpreters (e.g. Python 3.13+/3.15 on the dev machine), or machines without the 2–3 GB of DL dependencies, a hard dependency would make the project impossible to demo. Examiners also rarely have a toll-plaza video at hand.

**How:** All heavy imports (`ultralytics`, `easyocr`, `cv2`, `torch`) are performed lazily inside `try/except ImportError`. If they fail, or `--source sim` is chosen, the **Simulator**:
- generates plates from realistic state codes (MH, KA, DL, GJ, TN, UP, RJ, TS, …), RTO numbers and series, plus some BH-series; with a small probability injects OCR-style noise (O/0, I/1) so the backend correction path is exercised; occasionally reuses known registered/blacklisted plates from the backend;
- samples a vehicle class with realistic proportions (cars dominant);
- samples speed from a normal distribution (mean 22 km/h, σ = 7, clipped to 5–80 km/h; trucks/buses slightly slower, emergency faster), so roughly 10 % exceed the 30 km/h limit;
- draws a synthetic road with lane markings, coloured vehicle boxes, track IDs, plate text and speed using OpenCV/Pillow (or a placeholder if OpenCV is missing) for the MJPEG stream;
- posts events through the **same** API as the real pipeline.

`GET /health` reports `ai_mode: "simulation"` or `"yolov8"` so it is always transparent which mode produced the data. Results quoted from simulation are **not** CV accuracy results.

---

## 8. Evaluation Methodology

### 8.1 Detection metrics
- **IoU** = area(pred ∩ gt) / area(pred ∪ gt). A detection is a true positive if IoU ≥ 0.5 and class matches.
- **Precision** = TP / (TP + FP) — how many detections are real.
- **Recall** = TP / (TP + FN) — how many real vehicles were found.
- **F1** = 2PR / (P + R).
- **AP** = area under the precision–recall curve for one class; **mAP@0.5** = mean AP over classes at IoU 0.5; **mAP@0.5:0.95** = averaged over IoU thresholds 0.50 to 0.95 step 0.05 (COCO metric).

### 8.2 OCR metrics
- **Plate-level accuracy** = exact-match plates / total plates (the metric that matters for billing).
- **Character accuracy** = 1 − (edit distance / ground-truth length) (Levenshtein), averaged.
- Report both *before* and *after* confusion correction + voting to show the contribution of post-processing.

### 8.3 Speed metrics
- Mean Absolute Error (km/h) and MAPE vs reference speed (GPS/radar gun), per speed band.

### 8.4 Evaluation protocol
1. Collect ≥ 300 annotated frames from day, night, and rain conditions (annotate in CVAT / LabelImg / Roboflow, YOLO format).
2. `yolo val model=yolov8n.pt data=toll.yaml` → precision, recall, mAP.
3. Plate recognition — the module ships an evaluation script `ai_module/evaluate.py`:
   ```bash
   # real data: folder of plate images + labels.csv (filename,plate)
   python -m ai_module.evaluate --images data/plates --labels data/plates/labels.csv --out results.md
   # vehicle crops instead of plate crops (localise plate first)
   python -m ai_module.evaluate --images data/vehicles --labels data/vehicles/labels.csv --full-vehicle
   # simulation: N synthetic noisy OCR strings -> measures the cleanup/validator only
   python -m ai_module.evaluate --simulate 1000
   ```
   It reports exact-match accuracy, character accuracy (1 − Levenshtein/len), valid-format rate and average latency, both *raw* and *after correction*.
4. Record results in the table below.

| Metric | Target | Measured (fill in) |
|---|---|---|
| Vehicle detection precision | ≥ 0.90 | ____ |
| Vehicle detection recall | ≥ 0.90 | ____ |
| mAP@0.5 (vehicle classes) | ≥ 0.85 | ____ |
| Plate-level OCR accuracy (day) | ≥ 85 % | ____ |
| Character accuracy | ≥ 95 % | ____ |
| Speed MAE | ≤ 3 km/h | ____ |
| Throughput (CPU / GPU) | ≥ 5 / ≥ 20 FPS | ____ |

---

## 9. Limitations
1. COCO pre-trained model lacks Indian-specific classes (auto-rickshaw, e-rickshaw, tractor, ambulance) → heuristics are approximate.
2. Non-standard, dirty, damaged, stylised or hand-painted plates reduce OCR accuracy; Indian HSRP compliance is not universal.
3. Night/rain/fog/headlight glare require IR illumination and a camera with WDR.
4. Two-line speed method assumes straight-line motion in a calibrated lane; occlusion by large vehicles can hide smaller ones.
5. Centroid tracker can swap IDs in dense traffic.
6. CPU-only inference limits multi-camera real-time throughput.
7. Plate cloning detection is heuristic (spatio-temporal + class mismatch); colour/make verification would strengthen it.
8. Privacy: storing plate images is personal data under India's DPDP Act 2023 — retention policy required.
