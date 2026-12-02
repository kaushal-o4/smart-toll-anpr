# AI-BASED SMART BARRIER-FREE TOLL COLLECTION AND SPEED ENFORCEMENT SYSTEM USING ANPR

### A Project Report submitted in partial fulfilment of the requirements for the award of the degree of
## BACHELOR OF ENGINEERING / BACHELOR OF TECHNOLOGY
### in
## [Computer Engineering / Information Technology / Electronics & Telecommunication]

**Submitted by**

| Name | Roll No. / PRN |
|---|---|
| [Student Name 1] | [__________] |
| [Student Name 2] | [__________] |
| [Student Name 3] | [__________] |
| [Student Name 4] | [__________] |

**Under the guidance of**
**[Prof. Guide Name]**
[Designation], Department of [__________]

![College Logo](screenshots/college_logo.png)

**Department of [__________]**
**[College Name], [City]**
**Affiliated to [University Name]**
**Academic Year 2026 – 2027**

---

## CERTIFICATE

This is to certify that the project entitled **"AI-Based Smart Barrier-Free Toll Collection and Speed Enforcement System Using ANPR"** submitted by **[Student Names]** is a bonafide work carried out by them under my supervision and guidance in partial fulfilment of the requirements for the award of the degree of Bachelor of Engineering in [Branch] of [University Name] during the academic year 2026–2027.

| | | |
|---|---|---|
| **[Prof. Guide Name]**<br/>Project Guide | **[Prof. HOD Name]**<br/>Head of Department | **[Dr. Principal Name]**<br/>Principal |

**External Examiner:** ____________________ &nbsp;&nbsp; **Date:** __________ &nbsp;&nbsp; **Place:** __________

---

## DECLARATION

We hereby declare that the project report entitled **"AI-Based Smart Barrier-Free Toll Collection and Speed Enforcement System Using ANPR"** submitted to [College Name] is a record of original work done by us under the guidance of [Prof. Guide Name]. The work has not been submitted elsewhere for the award of any degree or diploma. Wherever we have used materials from other sources, due credit has been given by citing them in the References.

[Student Name 1] ______ &nbsp; [Student Name 2] ______ &nbsp; [Student Name 3] ______ &nbsp; [Student Name 4] ______

Date: __________

---

## ACKNOWLEDGEMENT

We express our sincere gratitude to our project guide **[Prof. Guide Name]** for invaluable guidance, constant encouragement and constructive criticism throughout this project. We are thankful to **[Prof. HOD Name]**, Head of the Department of [Branch], and **[Dr. Principal Name]**, Principal, for providing the facilities and environment needed for this work. We also thank all teaching and non-teaching staff of the department, and our families and friends for their support.

[Student Names]

---

## ABSTRACT

Conventional toll plazas in India require vehicles to slow down or stop at a barrier, causing congestion, fuel wastage and emissions, even after the nationwide adoption of FASTag. Separately, speed enforcement relies on dedicated radar guns or fixed speed cameras. This project presents **TollVision**, an AI-based **barrier-free (multi-lane free-flow) toll collection and speed enforcement system** that uses a single overhead camera per lane. A YOLOv8 deep-learning detector identifies and classifies vehicles, a classical computer-vision stage localises the number plate, and EasyOCR (CRAFT + CRNN) reads it. A position-aware correction algorithm fixes common OCR confusions (O↔0, I↔1, S↔5, B↔8) and validates the result against Indian registration formats including the BH series. A lightweight centroid/IoU tracker links detections across frames, and vehicle speed is computed from the time taken to cross two virtual lines a known distance apart (v = d/Δt × 3.6). Detection events are sent to a FastAPI backend which applies business rules: vehicle-class tariff plus 18 % GST, automatic deduction from FASTag balance then wallet (else a pending transaction), overspeed fines (₹500 + ₹100 per km/h above the limit, capped at ₹5 000), and detection of blacklisted, stolen and cloned (duplicate) plates. Results are stored in a normalised MySQL database, pushed to a React dashboard in real time over WebSockets, and summarised in reports (PDF/Excel/CSV), analytics and a regression-based revenue/traffic forecast. A simulation mode allows the complete system to be demonstrated on any computer without a GPU or deep-learning libraries. The system demonstrates that toll collection, enforcement and plaza management can be unified on commodity hardware using open-source tools.

**Keywords:** ANPR, YOLOv8, EasyOCR, barrier-free tolling, MLFF, speed estimation, FASTag, FastAPI, React, computer vision.

---

## TABLE OF CONTENTS

| Chapter | Title |
|---|---|
| | Certificate, Declaration, Acknowledgement, Abstract |
| | List of Figures, List of Tables, Abbreviations |
| 1 | Introduction |
| 2 | Literature Survey |
| 3 | Problem Statement and Objectives |
| 4 | Methodology |
| 5 | System Requirements and Design |
| 6 | Implementation |
| 7 | Testing |
| 8 | Results and Discussion |
| 9 | Advantages, Limitations and Applications |
| 10 | Future Scope |
| 11 | Conclusion |
| | References |
| | Appendices |

### List of Figures
| Fig. | Title | Source |
|---|---|---|
| 5.1 | System architecture | [02_SYSTEM_DESIGN §2](02_SYSTEM_DESIGN.md#2-system-architecture-diagram) |
| 5.2 | DFD Level 0/1/2 | [02 §3](02_SYSTEM_DESIGN.md#3-data-flow-diagrams) |
| 5.3 | ER diagram | [02 §4](02_SYSTEM_DESIGN.md#4-entity-relationship-diagram) |
| 5.4 | Use case diagram | [02 §5](02_SYSTEM_DESIGN.md#5-use-case-diagram) |
| 5.5 | Class diagram | [02 §6](02_SYSTEM_DESIGN.md#6-class-diagram) |
| 5.6–5.10 | Sequence diagrams | [02 §7](02_SYSTEM_DESIGN.md#7-sequence-diagrams) |
| 5.11 | Activity diagram | [02 §8](02_SYSTEM_DESIGN.md#8-activity-diagram--toll-pipeline-for-one-detection) |
| 5.12 | State diagrams | [02 §9](02_SYSTEM_DESIGN.md#9-state-diagrams) |
| 5.13 | Deployment diagram | [02 §11](02_SYSTEM_DESIGN.md#11-deployment-diagram) |
| 6.1 | YOLOv8 architecture | [05_AI_MODULE §2](05_AI_MODULE.md#2-vehicle-detection-with-yolov8) |
| 8.1–8.8 | UI screenshots | `docs/screenshots/` |

### Abbreviations
ANPR – Automatic Number Plate Recognition; MLFF – Multi-Lane Free Flow; NETC – National Electronic Toll Collection; NPCI – National Payments Corporation of India; NHAI – National Highways Authority of India; YOLO – You Only Look Once; OCR – Optical Character Recognition; CRAFT – Character Region Awareness for Text detection; CRNN – Convolutional Recurrent Neural Network; CTC – Connectionist Temporal Classification; IoU – Intersection over Union; mAP – mean Average Precision; JWT – JSON Web Token; RBAC – Role-Based Access Control; ORM – Object Relational Mapper; GST – Goods and Services Tax; HSRP – High Security Registration Plate.

---

## CHAPTER 1: INTRODUCTION

### 1.1 Background
India has one of the largest road networks in the world, and national highways are financed significantly through user fees collected at toll plazas. The Government made FASTag — an RFID-based prepaid tag under NPCI's National Electronic Toll Collection (NETC) programme — mandatory for vehicles at national-highway fee plazas from February 2021. FASTag sharply reduced cash handling, but plazas still have **physical barriers**: vehicles must decelerate, queue and wait for the boom to lift, and tag-read failures, blacklisted tags and low balances cause lane blockages.

The next step being discussed and piloted globally and in India is **barrier-free / Multi-Lane Free Flow (MLFF)** tolling, where gantry-mounted cameras and readers identify vehicles at highway speed and charge them without stopping. ANPR is a core enabler: the number plate is a universal identifier that every vehicle must carry, unlike a tag that can be missing, damaged or swapped.

At the same time, overspeeding is a leading cause of road accidents in India. Toll plazas and their approach zones are natural enforcement points, and the same camera that reads a plate can measure speed.

### 1.2 Motivation
- Eliminate stop-and-go at plazas → save time, fuel and emissions.
- Combine tolling and enforcement on one camera to reduce infrastructure cost.
- Automatically flag stolen, blacklisted and cloned-plate vehicles for police.
- Provide plaza managers with real-time dashboards and data-driven forecasting.
- Apply modern open-source deep learning (YOLOv8, EasyOCR) to a real Indian problem.

### 1.3 Scope of the Project
Software prototype comprising an AI module (camera agent), a backend server, a database and a web dashboard, demonstrable with recorded video, webcam or simulation. Payment gateways, SMS and e-mail are simulated. Physical gantry installation and legal e-challan integration are out of scope.

### 1.4 Organisation of the Report
Chapter 2 surveys the literature; Chapter 3 defines the problem and objectives; Chapter 4 explains the methodology; Chapter 5 gives requirements and design; Chapter 6 describes implementation; Chapter 7 covers testing; Chapter 8 presents results; Chapters 9–11 discuss advantages, limitations, future scope and conclusions.

---

## CHAPTER 2: LITERATURE SURVEY

### 2.1 Object detection
**Faster R-CNN** (Ren et al., 2015) introduced a Region Proposal Network sharing convolutional features with the detector, achieving high accuracy but as a two-stage method it is relatively slow for multi-camera real-time use.
**YOLO** (Redmon et al., CVPR 2016) reframed detection as a single regression problem from image pixels to box coordinates and class probabilities, achieving real-time speed. **YOLOv2/YOLO9000** (Redmon & Farhadi, 2017) added anchor boxes and batch normalisation; **YOLOv3** (2018) introduced multi-scale predictions with a Darknet-53 backbone; **YOLOv4** (Bochkovskiy et al., 2020) collected "bag of freebies/specials" training improvements. **Ultralytics YOLOv8** (Jocher et al., 2023) adopted an anchor-free decoupled head, C2f modules and a convenient Python API with pre-trained COCO weights. COCO (Lin et al., 2014) provides the car, motorcycle, bus and truck classes used here.

### 2.2 License plate recognition
Anagnostopoulos et al. (IEEE T-ITS, 2008) and Du et al. (IEEE TCSVT, 2013) surveyed ALPR, dividing it into plate detection, character segmentation and character recognition, and highlighting sensitivity to illumination, plate variety and camera angle. Deep-learning approaches merged stages: Laroca et al. (IJCNN 2018) used YOLO-based networks for real-time ALPR; Silva & Jung (ECCV 2018) proposed WPOD-NET to rectify plates captured at oblique angles. Indian plates add challenges — multiple fonts, two-line plates, non-standard decorations — and HSRP adoption is still incomplete.

### 2.3 Scene-text OCR
**CRAFT** (Baek et al., CVPR 2019) detects text by predicting character region and inter-character affinity scores, which handles irregular text well. **CRNN** (Shi, Bai & Yao, IEEE TPAMI 2017) combines CNN features with a bidirectional LSTM and **CTC** loss (Graves et al., ICML 2006) to recognise character sequences without explicit segmentation. **EasyOCR** (JaidedAI) packages CRAFT and a CRNN recogniser in an open-source Python library, which we use.

### 2.4 Vehicle tracking and speed estimation
**SORT** (Bewley et al., ICIP 2016) showed that simple Kalman-filter + Hungarian-assignment tracking achieves strong real-time performance; **ByteTrack** (Zhang et al., ECCV 2022) associates low-confidence boxes too. For fixed cameras with modest traffic, centroid/IoU association is adequate. Fernández-Llorca et al. (IET ITS, 2021) surveyed vision-based speed estimation, covering calibration (homography, vanishing points) and region-based methods such as distance-over-time between reference lines — the approach adopted here because it requires only one on-site distance measurement.

### 2.5 Electronic toll collection in India
NPCI's **NETC** programme defines the interoperable FASTag ecosystem (issuer banks, acquirer banks, toll plazas, central mapper). FASTag became mandatory at national-highway fee plazas from 15 February 2021. Government statements have discussed camera/ANPR-based barrier-less tolling and GNSS-based tolling as future directions.

### 2.6 Summary and research gap

| Work / system | Detection | Plate reading | Speed | Tolling | Gap addressed by TollVision |
|---|---|---|---|---|---|
| Classical ALPR (surveys 2008, 2013) | Edges/morphology | Template / SVM | — | — | Deep-learning detection + OCR |
| YOLO-based ALPR (Laroca 2018) | YOLO | CNN | — | — | Integrates tolling + speed |
| FASTag (NETC) | RFID | — | — | Yes, with barrier | Barrier-free, plate as identity |
| Speed cameras / radar | Radar | ALPR | Yes | — | Same camera for toll and speed |
| **TollVision (this work)** | YOLOv8 | EasyOCR + Indian-format correction | Two-line | FASTag → wallet → pending, GST, fines, fraud checks | End-to-end open-source platform with dashboard and analytics |

---

## CHAPTER 3: PROBLEM STATEMENT AND OBJECTIVES

### 3.1 Problem Statement
*To design and develop a barrier-free toll collection system that automatically identifies vehicles from camera video using deep-learning-based ANPR, classifies them for tariff, measures their speed, deducts toll from prepaid balances, imposes fines for overspeeding and flags fraudulent or wanted vehicles, while giving plaza staff a real-time web-based management console.*

### 3.2 Objectives
1. Detect and classify vehicles (car, SUV, truck, bus, bike, auto-rickshaw, emergency) in video using YOLOv8.
2. Localise and read Indian number plates with EasyOCR, achieving robust plate text through preprocessing, positional correction and regex validation.
3. Track vehicles and estimate speed using the two-virtual-line method with calibration.
4. Automate toll calculation (tariff + 18 % GST) and payment (FASTag → wallet → pending).
5. Automate overspeed fines and detect blacklisted, stolen, duplicate and unregistered vehicles.
6. Provide a secure (JWT + RBAC) web dashboard with live feed, real-time notifications, management screens, reports and analytics.
7. Ensure the system is deployable (Docker/cloud) and demonstrable without special hardware (simulation mode).

### 3.3 Constraints
Academic budget (open-source only), no access to a real toll plaza camera feed, PyTorch availability tied to Python version, simulated payment/SMS.

---

## CHAPTER 4: METHODOLOGY

### 4.1 Development model
An **iterative-incremental** model was followed: (1) requirement analysis and contract definition (`CONTRACT.md` — shared spec of tables, enums and APIs that let the AI, backend and frontend be built in parallel); (2) design; (3) parallel module implementation; (4) integration; (5) testing; (6) documentation. Each increment produced a demonstrable system (e.g. simulation → backend → dashboard first, then real CV).

### 4.2 Overall workflow
```mermaid
flowchart LR
  A[Video frame] --> B[YOLOv8 detection] --> C[Tracking] --> D[Speed via 2 lines]
  C --> E[Plate localisation] --> F[EasyOCR] --> G[Correction + validation]
  D & G --> H[Detection event] --> I[Backend toll engine]
  I --> J[(MySQL)] --> K[Dashboard / Reports]
  I --> L[Fines & alerts] --> K
```

### 4.3 Algorithms

**Algorithm 1 – Detection event generation (AI module)**
```
for each frame f at time t:
    dets ← YOLOv8(f) filtered to {car, motorcycle, bus, truck}, conf ≥ 0.35
    for d in dets: d.class ← refine(d.coco_class, d.box geometry, colour)
    tracks ← tracker.update(dets)
    for tr in tracks:
        speed ← speed_estimator.update(tr.id, tr.centroid_y, t)    # interpolated line crossings
        if tr in plate zone: plates[tr.id].append(OCR(preprocess(localise_plate(tr.crop))))
        if speed computed and not tr.reported:
            plate ← majority_vote(plates[tr.id]); POST event; tr.reported ← True
```

**Algorithm 2 – Toll processing (backend)**
```
plate ← normalise(raw); valid ← regex(plate)
if not valid: notify 'unreadable plate' (manual review); return   # no transaction
if vehicle not found: owner ← UNKNOWN; payment will be PENDING
violations ← []
if vehicle.blacklisted/stolen: violations += BLACKLISTED/STOLEN (HIGH)
if seen on other camera within 10 s or class ≠ registered class: violations += DUPLICATE_PLATE
toll ← tariff[class]; tax ← toll × 0.18
fine ← speed > limit ? min(500 + 100 × ceil(speed − limit), 5000) : 0
total ← toll + tax + fine
if exempt or total = 0: SUCCESS
elif fastag ≥ total: debit FASTag, SUCCESS
elif wallet ≥ total: debit wallet, SUCCESS
else: PENDING + notify
commit atomically; audit log; WebSocket broadcast; SMS (mock)
```

**Algorithm 3 – Speed estimation**: v (km/h) = d / (t₂ − t₁) × 3.6, with t₁, t₂ linearly interpolated line-crossing instants. Worked example: d = 10 m, Δt = 0.9 s → 40 km/h.

**Algorithm 4 – Revenue forecast**: linear regression of daily revenue on day index (numpy least squares) plus weekday seasonal offsets (mean residual per weekday); prediction interval ± 1.96 σ of residuals.

### 4.4 Tools and technologies

| Layer | Technology | Purpose |
|---|---|---|
| CV | Python, OpenCV, Ultralytics YOLOv8, EasyOCR, NumPy | Detection, OCR, image processing |
| Backend | FastAPI, Uvicorn, SQLAlchemy 2, Pydantic 2, PyJWT, bcrypt | REST/WebSocket API, ORM, security |
| Reports | reportlab, openpyxl, qrcode, pandas | PDF/Excel/CSV, QR receipts, analytics |
| Database | MySQL 8 (SQLite for dev) | Persistence |
| Frontend | React 18, Vite, Tailwind CSS, Radix UI, Recharts, TanStack Query, Framer Motion | Dashboard UI |
| DevOps | Docker, Docker Compose, nginx, GitHub Actions, Render | Deployment, CI |
| Testing | pytest, httpx, Postman, Locust | Testing |

---

## CHAPTER 5: SYSTEM REQUIREMENTS AND DESIGN

### 5.1 Hardware requirements
| Component | Minimum (demo) | Recommended (deployment) |
|---|---|---|
| Processor | Intel i5 / Ryzen 5, 4 cores | 8 cores |
| RAM | 8 GB | 16 GB |
| GPU | Not required (simulation / CPU) | NVIDIA GPU with CUDA (e.g. GTX 1650+ / Jetson Orin at edge) |
| Storage | 10 GB | SSD 256 GB + backup |
| Camera | Webcam / recorded video | 1080p IP camera, 30–60 fps, IR, WDR, global shutter preferred |

### 5.2 Software requirements
Windows 10/11 or Ubuntu 22.04; Python 3.10–3.12 (3.13+ for simulation-only AI); Node.js 18+; MySQL 8; modern browser; Docker (optional).

### 5.3 Functional and non-functional requirements
Detailed in the SRS: [01_SRS.md](01_SRS.md) — 57 functional requirements (FR-1 to FR-57) and 26 non-functional requirements.

### 5.4 System design
The architecture is three-tier and layered (edge AI → FastAPI services → MySQL; React presentation). All diagrams — architecture, DFD levels 0–2, ER, use case, class, sequence (toll deduction, overspeed, insufficient balance, login, report), activity, state, component and deployment — are in [02_SYSTEM_DESIGN.md](02_SYSTEM_DESIGN.md). Database design and normalisation are in [03_DATABASE.md](03_DATABASE.md).

---

## CHAPTER 6: IMPLEMENTATION

### 6.1 AI module (`ai_module/`)
- `detector.py` — lazy-loads YOLOv8 (`yolov8n.pt`), filters COCO ids 2, 3, 5, 7.
- `classifier.py` — refines to SUV / auto-rickshaw / emergency using area fraction, aspect ratio and beacon-colour fraction.
- `tracker.py` — greedy IoU + centroid association with miss counting.
- `speed_estimator.py` — two-line crossing with linear interpolation; instantaneous speed for overlay.
- `plate_detector.py` — optional plate YOLO weights, else contour-based localisation (aspect 2–6).
- `plate_reader.py` — upscale, bilateral filter, CLAHE, Otsu; EasyOCR with alphanumeric allow-list.
- `plate_validator.py` — cleanup, positional confusion correction, standard and BH regex.
- `pipeline.py`, `run.py` — orchestration and CLI; `simulator.py` — synthetic traffic and frames; `api_client.py` — HTTP client with retries and offline queue; `annotator.py` — drawing; `evaluate.py` — accuracy evaluation.
Details: [05_AI_MODULE.md](05_AI_MODULE.md).

### 6.2 Backend (`backend/app/`)
- `core/` — settings (pydantic-settings), enums, security (bcrypt, JWT), rate limiter, logging, exceptions.
- `db/` — engine/session (SQLite or MySQL), declarative base.
- `models/` — ORM entities (users, vehicles, transactions, violations, cameras, system tables).
- `schemas/` — Pydantic request/response models.
- `repositories/` — generic paginated CRUD plus specialised queries.
- `services/` — toll engine, fines, wallet, notifications + WebSocket manager, reports, analytics, SMS mock, seeding.
- `api/v1/routes/` — one router per resource, dependency-injected auth/RBAC.
Endpoints: [04_API_DOCUMENTATION.md](04_API_DOCUMENTATION.md).

### 6.3 Frontend (`frontend/src/`)
- `api/` — Axios client with JWT interceptor and per-resource modules.
- `context/` — Auth, real-time WebSocket, theme providers.
- `components/ui` — shadcn-style primitives (button, card, dialog, table…); `components/common` — DataTable, StatCard, ChartCard, StatusBadge, ConfirmDialog.
- `pages/` — Login, Dashboard, Live Camera, Vehicles, Transactions, Violations, Wallet, Reports, Analytics, Users, Settings, Logs, Notifications.
Walk-through: [13_CODE_WALKTHROUGH.md](13_CODE_WALKTHROUGH.md).

### 6.4 Key code — fine and toll computation (backend, simplified)
```python
# backend/app/services/fine_service.py (excerpt)
def overspeed_fine(speed: float, rules: TollRules) -> tuple[Decimal, Severity]:
    excess = speed - rules.speed_limit
    if excess <= 0:
        return Decimal("0.00"), Severity.LOW
    over = math.ceil(round(excess, 2))                      # whole km/h, rounded up
    fine = min(rules.base_fine + rules.per_kmph_fine * over, rules.fine_cap)
    severity = Severity.HIGH if over > 20 else Severity.MEDIUM if over > 10 else Severity.LOW
    return Decimal(str(fine)).quantize(Decimal("0.01")), severity

toll = vehicle_type.toll_amount
tax = (toll * Decimal(gst_percent) / 100).quantize(Decimal("0.01"))
total = toll + tax + fine
```

### 6.5 Security implementation
bcrypt password hashing; JWT (HS256) with expiry and refresh tokens; role checks as FastAPI dependencies; login rate limit 5/min/IP; ORM-only queries (SQL-injection safe); Pydantic validation; API key for AI ingestion; CORS allow-list; audit log of all critical actions.

---

## CHAPTER 7: TESTING
Strategy, 46 test cases (TC-01 to TC-46), API, performance and CV accuracy testing are documented in [08_TESTING_GUIDE.md](08_TESTING_GUIDE.md). Automated suites: backend `pytest` (API + services on a temporary SQLite DB) and AI-module `pytest` (validator, speed estimator, tracker, simulator, API client).

---

## CHAPTER 8: RESULTS AND DISCUSSION

> **Important:** values below are labelled by their origin. *Measured (simulation)* = measured by running the software on synthetic data — they verify the software logic, **not** real-world CV accuracy. *Expected* = targets from literature/benchmarks. *Real* columns must be filled after testing on real video.

### 8.1 Plate post-processing (measured, simulation)
`python -m ai_module.evaluate --simulate 1000` feeds 1 000 synthetic plates corrupted with typical OCR confusions into the validator:

| Stage | Samples | Exact match | Char accuracy | Valid format |
|---|---:|---:|---:|---:|
| OCR text, cleaned only | 1000 | 48.9 % | 94.69 % | 48.9 % |
| After positional correction | 1000 | 100.0 % | 100.0 % | 100.0 % |

Interpretation: on noise of the *kind the corrector models* (letter/digit look-alikes in fixed slots), correction recovers every plate. Real OCR errors also include missed/extra characters and other confusions, so real-world gains will be smaller — but this demonstrates why format-aware post-processing is essential for Indian plates.

### 8.2 Speed computation (verified)
| d (m) | Δt (s) | Computed (km/h) | Limit | Fine (₹) |
|---|---|---|---|---|
| 10 | 1.20 | 30.0 | 30 | 0 |
| 10 | 0.90 | 40.0 | 30 | 1 500 |
| 10 | 0.78 | 46.15 | 30 | 2 200 (excess rounded up to 17) |
| 10 | 0.36 | 100.0 | 30 | 5 000 (cap) |

### 8.3 Detection and OCR accuracy (to be measured on real data)
| Metric | Expected (target) | Real – Day | Real – Night | Real – Rain |
|---|---|---|---|---|
| Vehicle detection precision | ≥ 0.90 | ____ | ____ | ____ |
| Vehicle detection recall | ≥ 0.90 | ____ | ____ | ____ |
| mAP@0.5 (vehicles) | ≥ 0.85 | ____ | ____ | ____ |
| Plate exact-match accuracy | ≥ 85 % | ____ | ____ | ____ |
| Character accuracy | ≥ 95 % | ____ | ____ | ____ |
| Speed MAE (km/h) | ≤ 3 | ____ | ____ | ____ |

For reference, Ultralytics reports YOLOv8n COCO val mAP@0.5:0.95 ≈ 37.3 for all 80 classes; vehicle classes in clear road views are typically detected much more reliably than the COCO average.

### 8.4 System performance (fill after load test)
| Measure | Target | Measured |
|---|---|---|
| `/detections/event` p95 latency | < 300 ms | ____ |
| Dashboard stats p95 | < 500 ms | ____ |
| WebSocket push latency | < 1 s | ____ |
| AI throughput CPU / GPU | ≥ 5 / ≥ 20 FPS | ____ / ____ |

### 8.5 Functional results
With seed data (~30 days, 80–200 vehicles/day) and live simulation, all modules operate end-to-end: transactions with correct GST, FASTag/wallet deduction, pending settlement, overspeed fines (~10 % of simulated passes), blacklist/stolen alerts, reports in three formats, analytics heat-map and 7-day forecast. Automated AI-module tests: 58 of 60 passed in the documentation environment; the 2 failures were API-client tests due to the `requests` package not being installed in that venv (environmental, not logic). Update after the final test run.

### 8.6 Screenshots
Place screenshots in `docs/screenshots/` and reference them here:
Fig. 8.1 Login – `screenshots/login.png`; 8.2 Dashboard – `dashboard.png`; 8.3 Live Camera – `live_camera.png`; 8.4 Transactions – `transactions.png`; 8.5 Violations – `violations.png`; 8.6 Receipt PDF – `receipt.png`; 8.7 Analytics – `analytics.png`; 8.8 Reports – `reports.png`.

---

## CHAPTER 9: ADVANTAGES, LIMITATIONS AND APPLICATIONS

### 9.1 Advantages
1. No stopping at plazas → reduced congestion, fuel, emissions and travel time.
2. One camera serves tolling, speed enforcement and security screening.
3. Works even when FASTag is missing/damaged (plate as identity; wallet fallback; pending dues).
4. Automatic detection of stolen, blacklisted and cloned plates.
5. Real-time visibility and audit trail reduce leakage and fraud by staff.
6. Open-source, low-cost, deployable on-premise or in the cloud.
7. Data-driven planning via analytics and forecasting.

### 9.2 Limitations
1. OCR accuracy depends on plate condition, lighting, weather and camera placement; non-standard plates are hard.
2. Pre-trained COCO model lacks Indian-specific classes; class heuristics are approximate.
3. Speed accuracy depends on calibration, frame rate and tracking; not legally certified equipment.
4. Payments, SMS and e-mail are simulated; no integration with NETC, VAHAN or e-challan systems.
5. Single-process WebSocket hub and rate limiter — horizontal scaling needs Redis.
6. Privacy: plate images are personal data; governance required.

### 9.3 Applications
National/state highway toll plazas, expressways (MLFF), city congestion-pricing zones, parking facilities, campus/industrial gate access control, police checkpoints, school-zone speed enforcement.

---

## CHAPTER 10: FUTURE SCOPE
See [12_FUTURE_SCOPE_AND_CONCLUSION.md](12_FUTURE_SCOPE_AND_CONCLUSION.md). Highlights: fine-tuning YOLOv8 on Indian datasets (IDD), dedicated plate detector and transformer OCR; ByteTrack tracking; homography-based speed; RFID + ANPR fusion; NETC/UPI/e-challan integration; edge deployment on Jetson; Redis/Kafka for scaling; mobile app for owners; GNSS-based distance tolling.

---

## CHAPTER 11: CONCLUSION
The project designed and implemented TollVision, an end-to-end barrier-free toll collection and speed enforcement system based on ANPR. YOLOv8 detection, EasyOCR recognition with Indian-format correction, centroid/IoU tracking and two-line speed estimation feed a FastAPI toll engine that applies tariffs, GST, FASTag/wallet deduction, overspeed fines and fraud checks, persisting everything in a normalised relational database and presenting it in a real-time React dashboard with reports and analytics. The simulation mode ensures the complete workflow can be demonstrated anywhere, while the real CV pipeline is ready for evaluation on actual plaza video. The work shows that free-flow tolling and enforcement can be achieved with commodity hardware and open-source software, and provides a foundation for integration with India's national tolling and enforcement infrastructure.

---

## REFERENCES

1. J. Redmon, S. Divvala, R. Girshick and A. Farhadi, "You Only Look Once: Unified, Real-Time Object Detection," in *Proc. IEEE CVPR*, 2016, pp. 779–788.
2. J. Redmon and A. Farhadi, "YOLO9000: Better, Faster, Stronger," in *Proc. IEEE CVPR*, 2017.
3. J. Redmon and A. Farhadi, "YOLOv3: An Incremental Improvement," arXiv:1804.02767, 2018.
4. A. Bochkovskiy, C.-Y. Wang and H.-Y. M. Liao, "YOLOv4: Optimal Speed and Accuracy of Object Detection," arXiv:2004.10934, 2020.
5. G. Jocher, A. Chaurasia and J. Qiu, *Ultralytics YOLOv8*, version 8.0.0, 2023. [Online]. Available: https://github.com/ultralytics/ultralytics
6. S. Ren, K. He, R. Girshick and J. Sun, "Faster R-CNN: Towards Real-Time Object Detection with Region Proposal Networks," in *Advances in NeurIPS*, 2015.
7. T.-Y. Lin et al., "Microsoft COCO: Common Objects in Context," in *Proc. ECCV*, 2014.
8. Y. Baek, B. Lee, D. Han, S. Yun and H. Lee, "Character Region Awareness for Text Detection," in *Proc. IEEE CVPR*, 2019.
9. B. Shi, X. Bai and C. Yao, "An End-to-End Trainable Neural Network for Image-Based Sequence Recognition and Its Application to Scene Text Recognition," *IEEE TPAMI*, vol. 39, no. 11, 2017.
10. A. Graves, S. Fernández, F. Gomez and J. Schmidhuber, "Connectionist Temporal Classification: Labelling Unsegmented Sequence Data with Recurrent Neural Networks," in *Proc. ICML*, 2006.
11. JaidedAI, *EasyOCR*. [Online]. Available: https://github.com/JaidedAI/EasyOCR
12. C.-N. E. Anagnostopoulos, I. E. Anagnostopoulos, I. D. Psoroulas, V. Loumos and E. Kayafas, "License Plate Recognition From Still Images and Video Sequences: A Survey," *IEEE Trans. Intelligent Transportation Systems*, vol. 9, no. 3, 2008.
13. S. Du, M. Ibrahim, M. Shehata and W. Badawy, "Automatic License Plate Recognition (ALPR): A State-of-the-Art Review," *IEEE Trans. Circuits and Systems for Video Technology*, vol. 23, no. 2, 2013.
14. R. Laroca et al., "A Robust Real-Time Automatic License Plate Recognition Based on the YOLO Detector," in *Proc. IJCNN*, 2018.
15. S. M. Silva and C. R. Jung, "License Plate Detection and Recognition in Unconstrained Scenarios," in *Proc. ECCV*, 2018.
16. A. Bewley, Z. Ge, L. Ott, F. Ramos and B. Upcroft, "Simple Online and Realtime Tracking," in *Proc. IEEE ICIP*, 2016.
17. Y. Zhang et al., "ByteTrack: Multi-Object Tracking by Associating Every Detection Box," in *Proc. ECCV*, 2022.
18. D. Fernández Llorca et al., "Vision-based vehicle speed estimation: A survey," *IET Intelligent Transport Systems*, 2021.
19. G. Varma, A. Subramanian, A. Namboodiri, M. Chandraker and C. V. Jawahar, "IDD: A Dataset for Exploring Problems of Autonomous Navigation in Unconstrained Environments," in *Proc. IEEE WACV*, 2019.
20. National Payments Corporation of India, "National Electronic Toll Collection (NETC)." [Online]. Available: https://www.npci.org.in/what-we-do/netc-fastag/product-overview
21. K. Zuiderveld, "Contrast Limited Adaptive Histogram Equalization," in *Graphics Gems IV*, Academic Press, 1994.
22. C. Tomasi and R. Manduchi, "Bilateral Filtering for Gray and Color Images," in *Proc. IEEE ICCV*, 1998.
23. N. Otsu, "A Threshold Selection Method from Gray-Level Histograms," *IEEE Trans. Systems, Man, and Cybernetics*, vol. 9, no. 1, 1979.
24. M. Jones, J. Bradley and N. Sakimura, "JSON Web Token (JWT)," RFC 7519, IETF, 2015.
25. S. Ramírez, *FastAPI*. [Online]. Available: https://fastapi.tiangolo.com
26. IEEE Std 830-1998, *IEEE Recommended Practice for Software Requirements Specifications*.
27. Government of India, *Digital Personal Data Protection Act*, 2023.

---

## APPENDICES

**Appendix A – Installation:** [06_INSTALLATION_GUIDE.md](06_INSTALLATION_GUIDE.md)
**Appendix B – API reference:** [04_API_DOCUMENTATION.md](04_API_DOCUMENTATION.md)
**Appendix C – Database schema:** [03_DATABASE.md](03_DATABASE.md)
**Appendix D – User manual:** [USER_MANUAL.md](USER_MANUAL.md)
**Appendix E – Test cases:** [08_TESTING_GUIDE.md](08_TESTING_GUIDE.md)
**Appendix F – Business rules (quick reference)**

| Rule | Value |
|---|---|
| Tariff (₹) | BIKE 0 · CAR 65 · SUV 95 · AUTO_RICKSHAW 35 · BUS 220 · TRUCK 330 · EMERGENCY 0 |
| GST | 18 % of toll |
| Speed limit | 30 km/h (configurable) |
| Overspeed fine | ₹500 + ₹100 × (speed − limit), max ₹5 000 |
| Payment order | FASTag → wallet → PENDING |
| Duplicate plate | Same plate at different camera within 10 s, or class mismatch |
| Plate regex | `^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$`, BH: `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$` |

**Appendix G – Project timeline (Gantt)**
```mermaid
gantt
  title Project Plan (Academic Year 2026-27)
  dateFormat YYYY-MM-DD
  section Phase 1
  Topic selection & literature survey :a1, 2026-07-15, 30d
  Requirement analysis (SRS)          :a2, after a1, 15d
  section Phase 2
  System design (UML, DB)             :b1, after a2, 20d
  AI module development               :b2, after b1, 40d
  Backend development                 :b3, after b1, 40d
  Frontend development                :b4, after b1, 40d
  section Phase 3
  Integration & testing               :c1, after b3, 25d
  Real-video evaluation               :c2, after c1, 20d
  Documentation & report              :c3, after c1, 30d
```
