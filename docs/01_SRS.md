# Software Requirements Specification (SRS)

**Project:** AI-Based Smart Barrier-Free Toll Collection and Speed Enforcement System Using ANPR
**Codename:** TollVision
**Standard followed:** IEEE Std 830-1998 (Recommended Practice for Software Requirements Specifications)
**Version:** 1.0 &nbsp;|&nbsp; **Date:** December 2026

---

## Table of Contents
1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [Specific Requirements — Functional](#3-functional-requirements)
4. [Non-Functional Requirements](#4-non-functional-requirements)
5. [External Interface Requirements](#5-external-interface-requirements)
6. [Design Constraints](#6-design-constraints)
7. [Assumptions and Dependencies](#7-assumptions-and-dependencies)
8. [Requirements Traceability](#8-requirements-traceability-matrix)

---

## 1. Introduction

### 1.1 Purpose
This document specifies the functional and non-functional requirements of TollVision, a barrier-free (free-flow) toll plaza management system that uses Automatic Number Plate Recognition (ANPR) and computer-vision speed estimation to collect tolls and fine overspeeding vehicles without stopping traffic. It is intended for the project guide, examiners, developers and testers.

### 1.2 Scope
TollVision consists of three cooperating subsystems:

| Subsystem | Responsibility |
|---|---|
| **AI Module** (`ai_module`) | Reads video (file / webcam / simulation), detects vehicles with YOLOv8, localises and reads number plates with EasyOCR, tracks vehicles, estimates speed with the two-virtual-line method, and posts detection events to the backend. |
| **Backend** (`backend`) | FastAPI REST + WebSocket server. Validates plates, classifies vehicles into tariff classes, deducts toll from FASTag/wallet, issues overspeed and security violations, raises notifications, generates reports and analytics, and keeps an audit log. |
| **Frontend** (`frontend`) | React single-page dashboard for administrators and toll operators: live camera feed, vehicles, transactions, violations, wallets, reports, analytics, users, settings, logs, notifications. |

Out of scope: real bank/NPCI settlement, real SMS/e-mail gateway integration (mocked), physical camera procurement and installation, and legal e-challan integration with the VAHAN/Parivahan system (listed as future scope).

### 1.3 Definitions, Acronyms and Abbreviations

| Term | Meaning |
|---|---|
| ANPR / ALPR | Automatic Number (License) Plate Recognition |
| FASTag | RFID-based prepaid toll tag under India's National Electronic Toll Collection (NETC) programme run by NPCI |
| NETC | National Electronic Toll Collection |
| NPCI | National Payments Corporation of India |
| MLFF | Multi-Lane Free Flow — barrier-less tolling |
| YOLO | "You Only Look Once" — single-stage real-time object detector |
| OCR | Optical Character Recognition |
| CRAFT | Character Region Awareness for Text detection (text detector used by EasyOCR) |
| JWT | JSON Web Token (RFC 7519) |
| RBAC | Role-Based Access Control |
| ORM | Object Relational Mapper (SQLAlchemy) |
| GST | Goods and Services Tax (18 % applied on toll) |
| BH-series | Bharat-series registration plates (e.g. `22BH1234AB`) |
| Simulation mode | AI module mode that synthesises realistic detections when deep-learning libraries are unavailable |
| Pass / Event | A single vehicle crossing the toll gantry and being detected |

### 1.4 References
1. IEEE Std 830-1998, *IEEE Recommended Practice for Software Requirements Specifications*.
2. `CONTRACT.md` — binding integration contract of this project.
3. Redmon J. et al., "You Only Look Once: Unified, Real-Time Object Detection", CVPR 2016.
4. Jocher G., Chaurasia A., Qiu J., *Ultralytics YOLOv8*, 2023.
5. Baek Y. et al., "Character Region Awareness for Text Detection", CVPR 2019.
6. NPCI — National Electronic Toll Collection (NETC) programme documentation.
7. FastAPI documentation — https://fastapi.tiangolo.com

### 1.5 Overview
Section 2 describes the product context and users. Section 3 lists numbered functional requirements per module. Section 4 lists quality attributes. Sections 5–7 cover interfaces, constraints and assumptions.

---

## 2. Overall Description

### 2.1 Product Perspective
TollVision is a self-contained system that replaces the stop-and-pay barrier booth with an overhead camera gantry. It is designed to *complement* FASTag: a vehicle is identified by its number plate (camera), mapped to a registered vehicle, and charged against its FASTag balance or a backup wallet.

```mermaid
flowchart LR
  CAM[IP Cameras / Video] --> AI[AI Module<br/>YOLOv8 + EasyOCR + Tracker]
  AI -- "POST /detections/event (X-API-Key)" --> BE[FastAPI Backend]
  BE <--> DB[(MySQL 8 / SQLite)]
  BE -- "REST + WebSocket" --> FE[React Dashboard]
  FE --> U1((Admin))
  FE --> U2((Operator))
  BE -. mock .-> SMS[SMS / E-mail]
```

### 2.2 Product Functions (summary)
- Vehicle detection, classification and plate reading from video.
- Speed estimation between two virtual lines and automatic overspeed fines.
- Automatic toll deduction (FASTag → wallet → pending) with 18 % GST.
- Detection of blacklisted, stolen, duplicate (cloned) and unregistered plates.
- Real-time dashboard, live camera MJPEG feed and WebSocket notifications.
- Vehicle, wallet, camera, user and settings management.
- Receipts with QR code (JSON and PDF), e-mail receipt (mock).
- Reports (PDF / Excel / CSV), analytics, heat-map and revenue/traffic prediction.
- Audit log of every significant action.

### 2.3 User Classes and Characteristics

| User class | Description | Technical skill | Privileges |
|---|---|---|---|
| **Administrator** (`ADMIN`) | Plaza manager / IT admin | Moderate | Full access: CRUD on vehicles, cameras, users, tariffs, settings; waive fines; view logs |
| **Operator** (`OPERATOR`) | Toll booth / control-room staff | Basic computer literacy | Read vehicles; view and settle transactions; pay fines; recharge wallets; generate reports; simulate/upload detections |
| **AI Module** (system actor) | Edge process attached to a camera | — | Posts detection events using an API key |
| **Vehicle owner** (indirect) | Receives SMS/e-mail (mock) | — | No login in this version |

### 2.4 Operating Environment
- **Server:** Windows 10/11 or Linux (Ubuntu 22.04+), Python 3.10–3.12 for full AI (any Python 3.10+ for backend and simulation mode).
- **Database:** MySQL 8.0 (production) or SQLite 3 (development fallback).
- **Client:** Any modern browser (Chrome, Edge, Firefox ≥ last two versions), min. 1280×720 for best layout; responsive down to mobile width.
- **Optional:** NVIDIA GPU with CUDA for real-time YOLOv8 inference; Docker 24+.

### 2.5 Design and Implementation Constraints
See [Section 6](#6-design-constraints).

### 2.6 User Documentation
README, Installation Guide, User Manual, API documentation (also live at `/docs` Swagger UI).

---

## 3. Functional Requirements

Priority: **H** = must have, **M** = should have, **L** = nice to have.

### 3.1 Authentication & Authorisation (AUTH)

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | The system shall authenticate users with username **or** e-mail plus password via `POST /auth/login`. | H |
| FR-2 | Passwords shall be stored only as bcrypt hashes. | H |
| FR-3 | On success the system shall issue a JWT access token (8 h, or 7 days when *remember me* is selected) and a refresh token. | H |
| FR-4 | The system shall allow token renewal via `POST /auth/refresh`. | H |
| FR-5 | The login endpoint shall be rate-limited to 5 attempts per minute per IP address. | H |
| FR-6 | The system shall provide forgot-password and reset-password flows (reset token logged — mock e-mail). | M |
| FR-7 | Every protected endpoint shall enforce role-based access (`ADMIN`, `OPERATOR`). | H |
| FR-8 | Login, logout and failed logins shall be recorded in the audit log with IP address. | M |

### 3.2 AI Detection Module (AI)

| ID | Requirement | Priority |
|---|---|---|
| FR-9 | The AI module shall accept a video file, webcam index or `sim` as source (`python -m ai_module.run --source ...`). | H |
| FR-10 | The module shall detect vehicles using YOLOv8 (COCO classes car, motorcycle, bus, truck). | H |
| FR-11 | The module shall map detections to tariff classes CAR, SUV, TRUCK, BUS, BIKE, AUTO_RICKSHAW, EMERGENCY using class + size/aspect heuristics. | H |
| FR-12 | The module shall localise the number plate inside the vehicle box and read it with EasyOCR after preprocessing (grayscale, bilateral filter, CLAHE/threshold). | H |
| FR-13 | The module shall track vehicles across frames (centroid tracker) and assign persistent IDs. | H |
| FR-14 | The module shall estimate speed using two virtual lines a known distance apart: `v = d / Δt × 3.6` km/h. | H |
| FR-15 | The module shall post one event per vehicle to `POST /detections/event` with plate text, class, confidences, speed, timestamp and optional base64 images. | H |
| FR-16 | If deep-learning libraries are unavailable, the module shall run in **simulation mode** and generate realistic events. | H |
| FR-17 | Annotated frames (boxes, IDs, plate, speed) shall be viewable as MJPEG via `GET /cameras/{id}/stream`. | M |

### 3.3 Toll Processing Pipeline (TOLL)

| ID | Requirement | Priority |
|---|---|---|
| FR-18 | The backend shall normalise plate text: uppercase, strip spaces/hyphens, correct OCR confusions (O↔0, I↔1, S↔5, B↔8) by character position. | H |
| FR-19 | The backend shall validate plates against `^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$` or BH-series `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$`; an invalid (unreadable) plate creates no transaction but raises an "Unreadable number plate" notification for manual review and is audit-logged. | H |
| FR-20 | The backend shall compute toll from the vehicle-type tariff (registered type for known vehicles, detected type otherwise) (BIKE 0, CAR 65, SUV 95, AUTO 35, BUS 220, TRUCK 330, EMERGENCY 0) and add 18 % GST. | H |
| FR-21 | Exempt vehicles (BIKE, EMERGENCY) shall generate a ₹0 SUCCESS transaction. | H |
| FR-22 | Payment shall be deducted from FASTag balance first, then wallet; if both are insufficient the transaction shall be `PENDING` and a notification raised. | H |
| FR-23 | Each transaction shall have a unique `txn_id` (format `TXNyyyymmdd-nnnnnn`) and a QR-code payload. | H |
| FR-24 | Unregistered plates shall create a `PENDING` transaction with owner `UNKNOWN` and a notification. | H |
| FR-25 | Pending transactions shall be settleable by an operator via CASH or UPI. | H |
| FR-26 | The system shall provide a receipt (JSON and PDF with QR) and a mock e-mail receipt. | M |
| FR-27 | `POST /detections/simulate` shall generate 1–20 synthetic events through the same pipeline. | H |
| FR-28 | `POST /detections/upload` shall accept an image and run the AI module (or simulation) on it. | M |

### 3.4 Speed Enforcement & Violations (VIO)

| ID | Requirement | Priority |
|---|---|---|
| FR-29 | If measured speed exceeds `SPEED_LIMIT_KMPH` (default 30), an `OVERSPEED` violation shall be created with fine = ₹500 + ₹100 × ⌈speed − limit⌉ (excess rounded up to whole km/h), capped at ₹5000; severity LOW (≤ 10 km/h over), MEDIUM (11–20), HIGH (> 20). | H |
| FR-30 | The overspeed fine shall be attached to the transaction of the same pass (total = toll + tax + fine). | H |
| FR-31 | The same plate seen on two different cameras/lanes within 10 s, or a detected vehicle class differing from its registration (CAR↔SUV treated as compatible), shall raise a `DUPLICATE_PLATE` violation. | H |
| FR-32 | A pass by a blacklisted or stolen vehicle shall raise a `BLACKLISTED`/`STOLEN` violation and a HIGH severity notification. | H |
| FR-33 | Operators shall be able to create manual violations (`MANUAL`). | M |
| FR-34 | Violations shall be payable (status UNPAID → PAID) and waivable by admin only (→ WAIVED). | H |
| FR-35 | Evidence images shall be stored under `/media` and linked to the violation. | M |

### 3.5 Vehicle & Wallet Management (VEH)

| ID | Requirement | Priority |
|---|---|---|
| FR-36 | Users shall list, search, sort, filter and paginate registered vehicles. | H |
| FR-37 | Admin shall create, update and delete vehicles; plate, RC number and FASTag ID must be unique. | H |
| FR-38 | Admin/operator shall be able to mark a vehicle blacklisted (with reason) or stolen. | H |
| FR-39 | Admin shall update the toll amount of each vehicle type. | H |
| FR-40 | Operators shall recharge a vehicle's WALLET or FASTAG by UPI/CASH/CARD; every movement is recorded in `wallet_transactions` with balance-after. | H |

### 3.6 Cameras (CAM)

| ID | Requirement | Priority |
|---|---|---|
| FR-41 | Admin shall add, edit and delete cameras (code, name, location, lane, fps, resolution, stream URL). | H |
| FR-42 | The AI module shall send heartbeats; cameras without heartbeat may be shown OFFLINE. | M |
| FR-43 | The system shall provide a snapshot (JPEG) and MJPEG stream per camera. | M |

### 3.7 Dashboard, Analytics & Reports (DASH)

| ID | Requirement | Priority |
|---|---|---|
| FR-44 | Dashboard shall show today's vehicles, revenue, transactions, violations, overspeed count, active cameras, pending payments and day-over-day change %. | H |
| FR-45 | Dashboard shall show revenue chart (n days), hourly traffic, vehicle-type distribution, recent transactions and alerts. | H |
| FR-46 | Analytics shall provide revenue by day, violations by type, speed distribution, top vehicles, peak hours and a 7×24 heat-map. | M |
| FR-47 | Analytics shall predict revenue and traffic for the next *n* days using linear regression with weekday seasonality, including confidence bounds. | L |
| FR-48 | Users shall generate DAILY, WEEKLY, MONTHLY, REVENUE, VIOLATION or VEHICLE reports in PDF, Excel or CSV for a date range and download them later. | H |

### 3.8 Notifications (NOTIF)

| ID | Requirement | Priority |
|---|---|---|
| FR-49 | The system shall create notifications (INFO/WARNING/ALERT/SUCCESS) with severity for significant events. | H |
| FR-50 | New notifications, transactions and violations shall be pushed in real time over WebSocket `/api/v1/ws/notifications?token=<jwt>`. | H |
| FR-51 | Users shall view, mark-read, mark-all-read and see unread count. | H |
| FR-52 | SMS to owners shall be mocked via `sms_service.send()` and logged. | L |

### 3.9 Administration (ADM)

| ID | Requirement | Priority |
|---|---|---|
| FR-53 | Admin shall create, edit, delete (not self) and activate/deactivate users. | H |
| FR-54 | The system shall expose a static role→permission matrix. | L |
| FR-55 | Admin shall view and filter the audit log (action, user, date range). | H |
| FR-56 | Admin shall edit settings: SPEED_LIMIT_KMPH, GST_PERCENT, PLAZA_NAME, OVERSPEED_BASE_FINE, OVERSPEED_PER_KMPH. | H |
| FR-57 | `GET /health` shall report API, DB and AI mode status. | M |

---

## 4. Non-Functional Requirements

### 4.1 Performance
| ID | Requirement |
|---|---|
| NFR-1 | `POST /detections/event` shall complete the full toll pipeline in < 300 ms (p95) on a 4-core server with MySQL. |
| NFR-2 | Paginated list APIs shall respond in < 500 ms for 100 000 transactions (indexed on `created_at`, `vehicle_number`). |
| NFR-3 | AI pipeline shall process ≥ 15 FPS at 1280×720 with YOLOv8n on a mid-range GPU; ≥ 3–5 FPS on CPU (frame-skipping allowed). |
| NFR-4 | WebSocket push latency from event commit to dashboard shall be < 1 s on LAN. |
| NFR-5 | Dashboard initial load (production build, gzip) shall be < 3 s on 10 Mbps. |

### 4.2 Security
| ID | Requirement |
|---|---|
| NFR-6 | All DB access through SQLAlchemy ORM with bound parameters (no string-built SQL) to prevent SQL injection. |
| NFR-7 | Passwords hashed with bcrypt; JWT signed with HS256 using a secret from environment (`SECRET_KEY`). |
| NFR-8 | AI ingestion protected by `X-API-Key` (`AI_API_KEY`) or admin JWT. |
| NFR-9 | CORS restricted to configured frontend origins. |
| NFR-10 | Login rate-limited (5/min/IP); generic error message on failed login and forgot-password (no user enumeration). |
| NFR-11 | Input validated with Pydantic schemas; file uploads limited by type and size. |
| NFR-12 | HTTPS mandatory in production (TLS terminated at reverse proxy / platform). |
| NFR-13 | Audit trail of create/update/delete, login and settlement actions. |

### 4.3 Reliability & Availability
| ID | Requirement |
|---|---|
| NFR-14 | Target availability 99.5 % for the backend during plaza operating hours. |
| NFR-15 | The system shall degrade gracefully: if AI libraries are missing it runs in simulation mode; if MySQL URL is missing it uses SQLite. |
| NFR-16 | A failed toll deduction shall never lose a pass: the transaction is stored as `PENDING`. |
| NFR-17 | DB writes for a pass (transaction, wallet debit, violation) shall be atomic (single DB transaction). |
| NFR-18 | Daily database backups in production (see Deployment Guide). |

### 4.4 Usability
| ID | Requirement |
|---|---|
| NFR-19 | Responsive UI (desktop, tablet, mobile) with dark/light theme. |
| NFR-20 | Every action gives feedback (toast); destructive actions require confirmation. |
| NFR-21 | Tables support search, sort, filter and pagination. |
| NFR-22 | A new operator shall be able to settle a pending transaction within 5 minutes of training. |

### 4.5 Maintainability & Portability
| ID | Requirement |
|---|---|
| NFR-23 | Layered backend (routes → services → repositories → models) for separation of concerns. |
| NFR-24 | Configuration via environment variables (12-factor). |
| NFR-25 | Automated tests with pytest for backend and AI module. |
| NFR-26 | Containerised deployment via Docker Compose; database portable between SQLite and MySQL. |

---

## 5. External Interface Requirements

### 5.1 User Interfaces
React SPA with sidebar navigation: Login, Forgot/Reset Password, Dashboard, Live Camera, Vehicles, Transactions, Violations, Wallet, Reports, Analytics, Users (admin), Settings, Logs (admin), Notifications, 404. Wireframes in [14_UI_MOCKUPS.md](14_UI_MOCKUPS.md).

### 5.2 Hardware Interfaces
- IP cameras (RTSP/HTTP) or USB webcam, minimum 1080p @ 25–30 fps recommended for plate reading; IR illumination for night.
- Camera mounted on gantry 5–6 m high, 15–30° tilt; two virtual lines painted/calibrated a known distance apart (e.g. 10 m).
- Optional NVIDIA GPU.

### 5.3 Software Interfaces
| Interface | Detail |
|---|---|
| Database | MySQL 8 via PyMySQL driver (`mysql+pymysql://`), or SQLite |
| AI libraries | Ultralytics YOLOv8, EasyOCR (PyTorch), OpenCV |
| Report libraries | reportlab (PDF), openpyxl (Excel), qrcode |
| Analytics | numpy, pandas |

### 5.4 Communication Interfaces
- HTTP/1.1 REST JSON at `/api/v1` (port 8000), OpenAPI at `/docs`.
- WebSocket at `/api/v1/ws/notifications`.
- MJPEG `multipart/x-mixed-replace` for live streams.
- HTTPS (TLS 1.2+) in production.

---

## 6. Design Constraints
1. Backend in Python (FastAPI, SQLAlchemy 2.x ORM only); frontend React 18 + Vite.
2. Enum values, table names and API paths fixed by `CONTRACT.md`.
3. Deep-learning wheels (PyTorch) are not available for every Python version — the AI module must import them lazily and fall back to simulation.
4. Monetary values stored as `DECIMAL(10,2)` (never float).
5. Academic budget: open-source tools only; deployable on free tiers (Render etc.).

## 7. Assumptions and Dependencies
1. Every registered vehicle has a correct number plate conforming to Indian HSRP format.
2. Cameras have a clear view of the rear/front plate; night operation requires IR illumination.
3. The distance between virtual lines is measured on the road and remains fixed.
4. Clock of AI node and server are NTP-synchronised (timestamps used for duplicate detection).
5. Payment gateways, SMS and e-mail are simulated; real integration is future scope.
6. Toll tariffs are configurable and are illustrative, not official NHAI rates.

## 8. Requirements Traceability Matrix

| Module | FRs | Design (doc 02) | API (doc 04) | Tests (doc 08) |
|---|---|---|---|---|
| Auth | FR-1 – FR-8 | Seq. diagram "Login JWT" | `/auth/*` | TC-01 – TC-06 |
| AI | FR-9 – FR-17 | Component & activity diagrams | `/detections/*`, `/cameras/{id}/stream` | TC-31 – TC-38 |
| Toll | FR-18 – FR-28 | Seq. "Vehicle passes toll" | `/detections/event`, `/transactions/*` | TC-07 – TC-16 |
| Violations | FR-29 – FR-35 | Seq. "Overspeed fine", state diagram | `/violations/*` | TC-17 – TC-22 |
| Vehicles/Wallet | FR-36 – FR-40 | ER diagram | `/vehicles/*`, `/wallets/*` | TC-23 – TC-27 |
| Cameras | FR-41 – FR-43 | Deployment diagram | `/cameras/*` | TC-28 – TC-29 |
| Dashboard/Reports | FR-44 – FR-48 | Seq. "Report generation" | `/dashboard/*`, `/analytics/*`, `/reports/*` | TC-30, TC-39 – TC-40 |
| Notifications | FR-49 – FR-52 | DFD level 1 | `/notifications/*`, WS | TC-41 – TC-42 |
| Admin | FR-53 – FR-57 | Class diagram | `/users/*`, `/logs`, `/settings`, `/health` | TC-43 – TC-46 |
