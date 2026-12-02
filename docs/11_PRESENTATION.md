# Presentation Outline (with Speaker Notes)

17 slides, ~15 minutes + demo + Q&A. An HTML slide deck with the same content is in [`presentation.html`](presentation.html) — open it in a browser, use ← / → (or Space, PageUp/PageDown, Home/End), press **F** for full screen.

---

### Slide 1 — Title
**AI-Based Smart Barrier-Free Toll Collection and Speed Enforcement System Using ANPR (TollVision)**
Team names · Guide · Department · College · 2026–27
> *Notes:* Greet the panel, introduce team members and guide. "Our project removes the barrier from toll plazas using AI."

### Slide 2 — Problem
- Toll plazas still have barriers → queues, fuel waste, emissions
- FASTag read failures, low balance, blacklisted tags block lanes
- Speed enforcement needs separate radar/cameras
- Stolen and cloned-plate vehicles pass unnoticed
> *Notes:* Use a relatable example — a holiday weekend queue at a plaza. Emphasise *three* problems: congestion, enforcement, fraud.

### Slide 3 — Objectives
1. Detect & classify vehicles (YOLOv8)
2. Read Indian plates reliably (EasyOCR + correction)
3. Measure speed (two virtual lines)
4. Auto toll + GST, FASTag → wallet → pending
5. Auto fines & fraud alerts
6. Real-time secure dashboard, reports, analytics
> *Notes:* Map each objective to a module that you'll show later.

### Slide 4 — Literature Survey
- YOLO (Redmon 2016) → YOLOv8 (Ultralytics 2023): one-stage, real-time
- CRAFT (Baek 2019) + CRNN/CTC → EasyOCR
- ALPR surveys (Anagnostopoulos 2008, Du 2013); YOLO-based ALPR (Laroca 2018)
- FASTag / NETC (NPCI) — RFID, barrier-based
- **Gap:** no integrated open system for free-flow tolling + speed + fraud
> *Notes:* Keep to one line per work; end on the gap.

### Slide 5 — Proposed System
Camera → AI module → FastAPI → MySQL → React dashboard (+ WebSocket alerts)
> *Notes:* Explain the event-driven idea: the camera only reports *what it saw*; the server decides *what to charge*.

### Slide 6 — Architecture
Diagram: Edge (cameras + ai_module) / Application (routes → services → repositories) / Data (MySQL, media) / Presentation (React).
> *Notes:* Mention layered backend, API key for AI node, JWT for users.

### Slide 7 — AI Pipeline
Frame → YOLOv8 → class refinement → tracker → speed; plate localisation → preprocessing → EasyOCR → correction + regex + voting → event.
> *Notes:* Spend 1 minute here — this is the core.

### Slide 8 — YOLOv8
Backbone (C2f, SPPF) → Neck (PAN-FPN) → anchor-free decoupled head at 3 scales → NMS. COCO classes 2/3/5/7; heuristics for SUV/auto/emergency.
> *Notes:* "You only look once" = single pass. Anchor-free = predicts centre and box directly.

### Slide 9 — Plate Recognition
Preprocess: upscale, bilateral, CLAHE, Otsu. OCR: CRAFT + CRNN. Fix: `KA O5 MN 432I` → `KA05MN4321`. Regex incl. BH series. Result: 48.9 % → 100 % exact match on 1 000 synthetic noisy plates.
> *Notes:* Be honest that this is synthetic noise; real accuracy is measured with the evaluation script.

### Slide 10 — Speed Estimation
Two lines 10 m apart. v = d/Δt × 3.6. Example: Δt = 0.9 s → 40 km/h → fine ₹1 500. Interpolated crossing time; calibration with GPS runs.
> *Notes:* Do the arithmetic aloud. Mention ±1 frame error and interpolation.

### Slide 11 — Toll & Enforcement Logic
Flowchart: validate → lookup → blacklist/stolen/duplicate → toll + 18 % GST + fine → FASTag → wallet → PENDING. Tariff table.
> *Notes:* Highlight that a pass is never lost — insufficient balance becomes PENDING.

### Slide 12 — Database Design
12 tables, 3NF, DECIMAL money, indexes; ER highlights: vehicle–wallet 1:1, transactions ↔ violations.
> *Notes:* Explain deliberate snapshot columns for unregistered vehicles.

### Slide 13 — Tech Stack & Security
Python, OpenCV, YOLOv8, EasyOCR · FastAPI, SQLAlchemy, MySQL · React, Vite, Tailwind, Recharts · Docker, Render. Security: bcrypt, JWT, RBAC, rate limit, ORM, API key, CORS, audit log.

### Slide 14 — Dashboard & Features
Screenshots: Dashboard, Live Camera, Violations, Analytics. Reports PDF/Excel/CSV, QR receipt, predictions.
> *Notes:* Transition to live demo.

### Slide 15 — Live Demo
1. Login as admin  2. Dashboard  3. Simulate 5 vehicles  4. Overspeed alert pops up  5. Settle a pending txn → receipt  6. Generate report
> *Notes:* Have backend + frontend running before the viva; keep a screen recording as backup.

### Slide 16 — Results, Advantages & Limitations
Results table (simulation-verified logic, real-data metrics to fill). Advantages: no stopping, one camera for three jobs, fraud detection. Limitations: lighting/plate quality, COCO classes, not certified speed equipment, simulated payments.

### Slide 17 — Future Scope & Conclusion
Fine-tuned Indian models, RFID + ANPR fusion, NETC/e-challan integration, Jetson edge, Redis/Kafka scaling, owner mobile app. Conclusion: integrated, open, demonstrable free-flow tolling.
**Thank you — Questions?**
