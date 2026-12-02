# TollVision — AI-Based Smart Barrier-Free Toll Collection & Speed Enforcement System Using ANPR

> Final-year engineering project. A single overhead camera per lane detects vehicles with **YOLOv8**, reads Indian number plates with **EasyOCR**, measures speed with **two virtual lines**, and a **FastAPI** backend automatically deducts toll (FASTag → wallet → pending), fines overspeeding and flags blacklisted / stolen / cloned plates — all visible live on a **React** dashboard.

![Python](https://img.shields.io/badge/Python-3.10--3.12%20(AI)%20%7C%203.10%2B%20(backend)-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React%2018-20232A?logo=react&logoColor=61DAFB)
![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-blueviolet)
![MySQL](https://img.shields.io/badge/MySQL%208-4479A1?logo=mysql&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

![TollVision live camera: ANPR and two-line speed detection](docs/screenshots/live-camera.jpg)

⭐ If you find this project useful, please star the repo!

---

## Table of Contents
- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Folder Structure](#folder-structure)
- [Quick Start](#quick-start)
- [Demo Credentials](#demo-credentials)
- [Business Rules](#business-rules)
- [Screenshots](#screenshots)
- [API Summary](#api-summary)
- [Documentation](#documentation)
- [Author](#author)
- [License](#license)

---

## Features

**AI / Computer Vision**
- Vehicle detection with YOLOv8 (COCO car / motorcycle / bus / truck) and refinement into CAR, SUV, TRUCK, BUS, BIKE, AUTO_RICKSHAW, EMERGENCY
- Number-plate localisation + EasyOCR with preprocessing (bilateral filter, CLAHE, Otsu)
- Indian plate validation (standard + **BH-series**) with position-aware OCR correction (O↔0, I↔1, S↔5, B↔8)
- IoU / centroid multi-object tracking
- Speed estimation between two virtual lines (`v = d / Δt × 3.6`) with interpolated crossing times
- **Simulation mode** — realistic synthetic traffic when PyTorch / video is unavailable, so the whole system demos anywhere

**Toll & Enforcement**
- Tariff by vehicle class + 18 % GST; exempt bikes & emergency vehicles
- Automatic deduction: FASTag → wallet → `PENDING` (+ notification); settle later by cash/UPI
- Overspeed fines (₹500 + ₹100 per km/h over the limit, max ₹5 000)
- Blacklisted / stolen vehicle alerts (HIGH severity), duplicate / cloned-plate detection, unregistered-vehicle handling
- QR-coded receipts (JSON + PDF), mock e-mail and SMS

**Management Dashboard**
- Real-time dashboard via WebSocket, live MJPEG camera feed, detection log
- Vehicles, transactions, violations, wallets, cameras, users, settings, audit logs, notifications
- Reports in PDF / Excel / CSV; analytics, 7×24 heat-map and revenue/traffic forecast
- JWT auth with refresh tokens, role-based access (ADMIN / OPERATOR), login rate limiting, dark/light theme, responsive UI

---

## Architecture

```mermaid
flowchart LR
  subgraph Edge["Toll gantry (edge)"]
    CAM[IP cameras / video] --> AI["ai_module<br/>YOLOv8 · Tracker · EasyOCR · Speed"]
  end
  subgraph Server["Application server"]
    API["FastAPI /api/v1<br/>routes → services → repositories"]
    WS[WebSocket hub]
    DB[(MySQL 8 / SQLite)]
    MEDIA[(media & reports)]
  end
  subgraph Client["Control room"]
    UI["React dashboard<br/>Vite · Tailwind · Recharts"]
  end
  AI -- "POST /detections/event (X-API-Key)" --> API
  API --> DB
  API --> MEDIA
  API --> WS
  UI -- "REST + JWT" --> API
  WS -- "live events" --> UI
```

Full diagrams (DFD, ER, UML, sequence, deployment): [docs/02_SYSTEM_DESIGN.md](docs/02_SYSTEM_DESIGN.md).

---

## Tech Stack

| Layer | Technologies |
|---|---|
| AI module | Python, OpenCV, Ultralytics YOLOv8, EasyOCR (CRAFT + CRNN), NumPy |
| Backend | FastAPI, Uvicorn, SQLAlchemy 2 ORM, Pydantic 2, PyJWT, bcrypt, reportlab, openpyxl, qrcode, pandas |
| Database | MySQL 8 (production), SQLite (zero-config fallback) |
| Frontend | React 18, Vite, Tailwind CSS 3, Radix UI (shadcn-style), Framer Motion, React Router 6, Axios, TanStack Query, Recharts, lucide-react, sonner |
| DevOps | Docker, Docker Compose, nginx, Render, GitHub Actions |
| Testing | pytest, httpx TestClient, Postman, Locust |

---

## Folder Structure

```
smart-toll-anpr/
├── ai_module/              # CV pipeline (python -m ai_module.run)
│   ├── run.py              # CLI entry point
│   ├── pipeline.py         # orchestration (detect → track → OCR → speed → event)
│   ├── detector.py         # YOLOv8 vehicle detector (lazy import)
│   ├── classifier.py       # COCO → Indian tariff class heuristics
│   ├── tracker.py          # IoU + centroid tracker
│   ├── speed_estimator.py  # two-virtual-line speed
│   ├── plate_detector.py   # plate localisation
│   ├── plate_reader.py     # preprocessing + EasyOCR
│   ├── plate_validator.py  # cleanup, OCR-confusion fix, regex
│   ├── simulator.py        # synthetic traffic & frames
│   ├── annotator.py        # draws boxes / lines / labels
│   ├── api_client.py       # HTTP client with retry + offline queue
│   ├── evaluate.py         # OCR accuracy evaluation
│   ├── config.py           # all tunables (AIConfig)
│   └── tests/
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI app factory
│   │   ├── core/           # config, security, enums, rate limit, logging
│   │   ├── db/             # engine, session, base
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── repositories/   # data access
│   │   ├── services/       # toll, fines, wallet, reports, analytics, realtime…
│   │   ├── api/v1/routes/  # REST + WebSocket routers
│   │   └── utils/
│   ├── tests/
│   └── requirements.txt
├── frontend/               # React + Vite SPA
│   └── src/ (api, components, context, hooks, lib, pages)
├── database/               # schema.sql, seed.sql (MySQL 8)
├── docker/                 # docker-compose.yml, nginx.conf
└── docs/                   # documentation (SRS, design, report, viva, slides…)
```

---

## Quick Start

### Prerequisites
Python 3.10+ (3.10–3.12 for real YOLOv8/EasyOCR — on 3.13+ the AI module runs in simulation mode), Node.js 18+, optionally MySQL 8 and Docker.

### 1. Backend (SQLite by default)
```bash
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Tables are created and demo data seeded automatically on first run.
API docs: http://localhost:8000/docs · Health: http://localhost:8000/health

**Use MySQL instead:** set `DATABASE_URL` (in `backend/.env` or the environment):
```env
DATABASE_URL=mysql+pymysql://tollvision:password@localhost:3306/tollvision
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev          # http://localhost:5173  (VITE_API_URL defaults to http://localhost:8000/api/v1)
```

### 3. AI module (simulation)
From the repository root, with the backend running:
```bash
pip install requests numpy pillow                      # lightweight deps for simulation
python -m ai_module.run --source sim --camera CAM-01 --api http://localhost:8000/api/v1
```
Real video (Python 3.10–3.12 with `pip install ultralytics easyocr opencv-python`):
```bash
python -m ai_module.run --source traffic.mp4 --camera CAM-03 --mode yolov8 --show
```
Make sure `AI_API_KEY` is the **same** for the backend and the AI module (set the env var in both).

### 4. Docker Compose
```bash
docker compose -f docker/docker-compose.yml up --build
```
Starts MySQL, the backend and the nginx-served frontend. See [docs/07_DEPLOYMENT_GUIDE.md](docs/07_DEPLOYMENT_GUIDE.md).

Detailed steps & troubleshooting: [docs/06_INSTALLATION_GUIDE.md](docs/06_INSTALLATION_GUIDE.md).

---

## Demo Credentials

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `Admin@123` |
| Operator | `operator` | `Operator@123` |

> Change these before any non-demo deployment.

---

## Business Rules

| Rule | Value |
|---|---|
| Tariff (₹) | BIKE 0 · CAR 65 · SUV 95 · AUTO_RICKSHAW 35 · BUS 220 · TRUCK 330 · EMERGENCY 0 |
| Tax | 18 % GST on toll; total = toll + tax + fine |
| Speed limit | 30 km/h (configurable) |
| Overspeed fine | ₹500 + ₹100 × (speed − limit), capped at ₹5 000 |
| Payment order | FASTag → wallet → PENDING + notification |
| Duplicate plate | Same plate on different camera within 10 s, or class ≠ registered class |
| Plate format | `^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$` or BH `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$` |

Worked speed example: lines 10 m apart, Δt = 0.9 s → 10 / 0.9 × 3.6 = **40 km/h** → fine ₹1 500.

---

## Screenshots

**Dashboard** — today's KPIs, revenue trend, vehicle mix

![Dashboard](docs/screenshots/dashboard.jpg)

**Live Camera** — ANPR + two-line speed detection (simulation mode), live detection feed

![Live Camera](docs/screenshots/live-camera.jpg)

**Transactions** — automatic toll deduction with GST, overspeed fines, pending payments

![Transactions](docs/screenshots/transactions.jpg)

Wireframes of every page: [docs/14_UI_MOCKUPS.md](docs/14_UI_MOCKUPS.md).

---

## API Summary

Base URL `/api/v1`, JSON, JWT Bearer (AI module uses `X-API-Key`). Interactive docs at `/docs`.

| Group | Endpoints |
|---|---|
| Auth | `POST /auth/login`, `/auth/refresh`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/logout`; `GET /auth/me` |
| Dashboard | `GET /dashboard/stats`, `/revenue-chart`, `/hourly-traffic`, `/vehicle-distribution`, `/recent-transactions`, `/alerts` |
| Vehicles | CRUD `/vehicles`, `/vehicles/by-number/{no}`, `/vehicles/{id}/blacklist`, `/vehicles/{id}/stolen`, `/vehicle-types` |
| Transactions | `GET /transactions`, `/{id}`, `/{id}/receipt`, `/{id}/receipt.pdf`; `POST /{id}/settle`, `/{id}/email-receipt` |
| Violations | `GET/POST /violations`, `POST /{id}/pay`, `/{id}/waive` |
| Wallets | `GET /wallets`, `/wallets/{vehicle_id}/history`; `POST /wallets/{vehicle_id}/recharge` |
| Cameras | CRUD `/cameras`, `/{id}/heartbeat`, `/{id}/snapshot`, `/{id}/stream` (MJPEG) |
| Detections | `POST /detections/event`, `/simulate`, `/upload`; `GET /detections/live` |
| Reports / Analytics | `/reports`, `/reports/generate`, `/reports/{id}/download`; `/analytics/overview`, `/heatmap`, `/predictions` |
| Admin | `/users`, `/users/permissions`, `/logs`, `/settings`, `/notifications`, WebSocket `/ws/notifications` |
| Health | `GET /health` |

Full reference with request/response examples: [docs/04_API_DOCUMENTATION.md](docs/04_API_DOCUMENTATION.md).

---

## Documentation

| # | Document |
|---|---|
| 01 | [Software Requirements Specification (IEEE 830)](docs/01_SRS.md) |
| 02 | [System Design — architecture, DFD, ER, UML](docs/02_SYSTEM_DESIGN.md) |
| 03 | [Database Design](docs/03_DATABASE.md) |
| 04 | [API Documentation](docs/04_API_DOCUMENTATION.md) |
| 05 | [AI Module](docs/05_AI_MODULE.md) |
| 06 | [Installation Guide](docs/06_INSTALLATION_GUIDE.md) |
| 07 | [Deployment Guide](docs/07_DEPLOYMENT_GUIDE.md) |
| 08 | [Testing Guide](docs/08_TESTING_GUIDE.md) |
| 09 | [Project Report (black book)](docs/09_PROJECT_REPORT.md) |
| 10 | [Viva Questions](docs/10_VIVA_QUESTIONS.md) |
| 11 | [Presentation outline](docs/11_PRESENTATION.md) · [HTML slides](docs/presentation.html) |
| 12 | [Future Scope & Conclusion](docs/12_FUTURE_SCOPE_AND_CONCLUSION.md) |
| 13 | [Code Walkthrough](docs/13_CODE_WALKTHROUGH.md) |
| 14 | [UI Mock-ups](docs/14_UI_MOCKUPS.md) |
| — | [User Manual](docs/USER_MANUAL.md) |

---

## Author

**Kaushal Suryawanshi** — [GitHub @kaushal-o4](https://github.com/kaushal-o4) · [LinkedIn](https://www.linkedin.com/in/kaushal-suryawanshi-56272b32b) · 📧 kaushalsurya9199@gmail.com

Final-year engineering project, Academic Year 2026–27.

---

## License

Released under the [MIT License](LICENSE).

```
MIT License — Copyright (c) 2026 TollVision Team
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software...
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
```

Pre-trained YOLOv8 weights are distributed by Ultralytics under AGPL-3.0; EasyOCR under Apache-2.0 — review their licences before commercial use.
