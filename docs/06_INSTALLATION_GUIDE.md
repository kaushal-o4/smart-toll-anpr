# Installation Guide

This guide sets up TollVision on a developer / demo machine (Windows 10/11 or Linux). For servers and cloud see [07_DEPLOYMENT_GUIDE.md](07_DEPLOYMENT_GUIDE.md).

---

## 1. Prerequisites

| Software | Version | Needed for | Notes |
|---|---|---|---|
| **Python** | 3.10 – 3.12 **recommended** | Backend + full AI (YOLOv8/EasyOCR) | PyTorch wheels (required by `ultralytics` and `easyocr`) are published only for specific Python versions. On **Python 3.13+** (incl. 3.15) the backend runs normally and the AI module runs in **simulation mode**. |
| **Node.js** | 18+ (22 LTS tested) | Frontend | Includes `npm` |
| **Git** | any | Clone repo | |
| **MySQL** | 8.0 | Optional (production DB) | SQLite is used automatically when `DATABASE_URL` is not set |
| **Docker Desktop / Engine** | 24+ with Compose v2 | Optional | One-command full stack |
| GPU + CUDA | optional | Real-time YOLO | CPU works (slower) |

Hardware (demo): 4-core CPU, 8 GB RAM, 5 GB free disk (≈ 3 GB extra for PyTorch if full AI is installed).

Check versions:
```bash
python --version      # Windows may use: py -3.12 --version
node --version
npm --version
```

---

## 2. Get the Source

```bash
git clone https://github.com/<your-username>/smart-toll-anpr.git
cd smart-toll-anpr
```

Folder overview: `backend/` (FastAPI), `ai_module/` (CV pipeline), `frontend/` (React), `database/` (SQL), `docker/` (compose), `docs/`.

---

## 3. Backend Setup

### 3.1 Windows (PowerShell)
```powershell
cd backend
py -3.12 -m venv .venv            # or: python -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env            # then edit values if needed
uvicorn app.main:app --reload --port 8000
```

### 3.2 Linux / macOS (bash)
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

On first start the backend:
1. creates all tables (SQLAlchemy `create_all`) in `backend/tollvision.db` (SQLite) or the MySQL database in `DATABASE_URL`;
2. seeds demo data if the database is empty (`SEED_ON_STARTUP=true`) — users, 7 vehicle types, 4 cameras, ~60 vehicles, ~30 days of transactions/violations.

Verify:
- http://localhost:8000/health → `{"status":"ok","db":"ok","ai_mode":"simulation"}`
- http://localhost:8000/docs → Swagger UI

> The backend imports the sibling `ai_module` package for `/detections/upload` and the MJPEG stream; run uvicorn from inside `backend/` (the app adds the repository root to `sys.path`).

---

## 4. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env        # Windows: copy .env.example .env
npm run dev
```
Open **http://localhost:5173** and log in:

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `Admin@123` |
| Operator | `operator` | `Operator@123` |

Production build: `npm run build` → static files in `frontend/dist/` (serve with nginx or any static host); `npm run preview` to test locally.

---

## 5. AI Module Setup

### 5.1 Simulation mode (works on any Python 3.10+, no deep-learning installs)
The CLI needs only `requests` (HTTP client) and optionally `numpy`/`pillow` (synthetic frames). Install them into any venv — e.g. the backend venv already has numpy and pillow:
```bash
pip install requests numpy pillow
```
From the **repository root** (with the backend running):
```bash
python -m ai_module.run --source sim --camera CAM-01 --api http://localhost:8000/api/v1 --interval 3
```
A synthetic event is posted every 3 s; watch the Dashboard / Live Camera page update in real time. Useful flags: `--max-events 20`, `--duration 60`, `--seed 42`, `--no-send` (print only), `--show` (OpenCV window, requires OpenCV), `--speed-limit 40`, `-v`.

The demo **Simulate** button in the UI (`POST /detections/simulate`) does the same without running the CLI.

### 5.2 Full YOLOv8 + EasyOCR mode (Python 3.10–3.12)
Create a separate venv (keeps the backend venv light):
```bash
python3.11 -m venv .venv-ai
# Windows: .\.venv-ai\Scripts\Activate.ps1   Linux: source .venv-ai/bin/activate
pip install opencv-python ultralytics easyocr numpy pillow requests
# GPU (optional): install the CUDA build of torch first, see https://pytorch.org/get-started/locally/
python -m ai_module.run --source traffic.mp4 --camera CAM-03 --mode yolov8 --show
python -m ai_module.run --source webcam --camera CAM-02 --show
```
First run downloads `yolov8n.pt` (~6 MB) and EasyOCR models (~100 MB) — needs internet once.

If imports fail, the module logs a warning and falls back to simulation automatically (`--mode auto`, the default).

### 5.3 Evaluate plate recognition
```bash
python -m ai_module.evaluate --simulate 1000
python -m ai_module.evaluate --images data/plates --labels data/plates/labels.csv --out results.md
```

---

## 6. MySQL Setup (optional — production-like)

### 6.1 Install
- **Windows:** MySQL Installer (Community) → Server 8.0 + Workbench; note the root password. Add `C:\Program Files\MySQL\MySQL Server 8.0\bin` to PATH.
- **Ubuntu:** `sudo apt update && sudo apt install mysql-server && sudo mysql_secure_installation`

### 6.2 Create database and user
```sql
-- mysql -u root -p
CREATE DATABASE tollvision CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'tollvision'@'localhost' IDENTIFIED BY 'StrongPass@123';
GRANT ALL PRIVILEGES ON tollvision.* TO 'tollvision'@'localhost';
FLUSH PRIVILEGES;
```

### 6.3 Load schema and seed (two options)
**Option A — SQL files:**
```bash
mysql -u tollvision -p tollvision < database/schema.sql
mysql -u tollvision -p tollvision < database/seed.sql
```
**Option B — let the backend do it:** just set `DATABASE_URL` and start the backend; tables are created and seeded on start-up.

### 6.4 Point the backend at MySQL
In `backend/.env`:
```env
DATABASE_URL=mysql+pymysql://tollvision:StrongPass%40123@localhost:3306/tollvision?charset=utf8mb4
```
(URL-encode special characters in the password: `@` → `%40`, `#` → `%23`.)

---

## 7. Environment Variables

### 7.1 Backend (`backend/.env`)
| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///<backend>/tollvision.db` | SQLAlchemy URL; MySQL: `mysql+pymysql://user:pass@host:3306/tollvision` |
| `SECRET_KEY` | dev value | JWT signing key — **set a long random value in production** (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
| `JWT_ALGORITHM` | `HS256` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | 8 h |
| `REMEMBER_ME_EXPIRE_DAYS` | `7` | |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `14` | |
| `RESET_TOKEN_EXPIRE_MINUTES` | `30` | |
| `AI_API_KEY` | `tollvision-ai-key` | Shared secret for `X-API-Key` — must match the AI module |
| `LOGIN_RATE_LIMIT_PER_MIN` | `5` | |
| `CORS_ORIGINS` | `http://localhost:5173,…` | Comma-separated allowed origins |
| `STREAM_REQUIRE_AUTH` | `false` | Require token for MJPEG/snapshot |
| `SEED_ON_STARTUP` | `true` | Seed demo data into an empty DB |
| `SEED_HISTORY_DAYS` | `30` | Days of history generated |
| `SPEED_LIMIT_KMPH` | `30` | Initial value (DB `settings` overrides at runtime) |
| `GST_PERCENT` | `18` | |
| `PLAZA_NAME` | `TollVision Smart Plaza - NH48` | |
| `OVERSPEED_BASE_FINE` / `OVERSPEED_PER_KMPH` / `OVERSPEED_FINE_CAP` | `500` / `100` / `5000` | |
| `DUPLICATE_WINDOW_SECONDS` | `10` | |
| `MEDIA_DIR` / `REPORTS_DIR` | `backend/media`, `backend/generated_reports` | |
| `LOG_LEVEL`, `ENV` | `INFO`, `development` | |

### 7.2 AI module (environment)
| Variable | Default | Description |
|---|---|---|
| `TOLLVISION_API` | `http://localhost:8000/api/v1` | Backend base URL (or `--api`) |
| `AI_API_KEY` | `tollvision-dev-ai-key` | Sent as `X-API-Key` (or `--api-key`). **Set it to the same value as the backend's `AI_API_KEY`.** |
| `SPEED_LIMIT_KMPH` | `30` | For on-screen overspeed colouring |

### 7.3 Frontend (`frontend/.env`)
| Variable | Default | Description |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000/api/v1` | Backend base URL baked in at build time; in Docker `/api/v1` (nginx proxy) |

---

## 8. Running Everything (checklist)
1. Terminal 1 — `cd backend && .venv\Scripts\activate && uvicorn app.main:app --reload`
2. Terminal 2 — `cd frontend && npm run dev`
3. Terminal 3 (optional) — `python -m ai_module.run --source sim --camera CAM-01`
4. Browser → http://localhost:5173 → login `admin / Admin@123`.

Docker alternative: `docker compose -f docker/docker-compose.yml up --build` → see the Deployment Guide.

---

## 9. Running Tests
```bash
cd backend && pytest -q
cd .. && python -m pytest ai_module/tests -q
```
Details: [08_TESTING_GUIDE.md](08_TESTING_GUIDE.md).

---

## 10. Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled` | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pip install ultralytics` / `torch` fails: *No matching distribution* | Python version without PyTorch wheels (e.g. 3.13+) | Use Python 3.10–3.12 for the AI venv, or stay in simulation mode |
| `/health` shows `ai_mode: simulation` though you installed YOLO | AI libs installed in a different venv than the backend | Install them in the backend venv too, or run the AI CLI from the AI venv (events still reach the backend) |
| `ModuleNotFoundError: No module named 'app'` | uvicorn started from wrong folder | `cd backend` first |
| `ModuleNotFoundError: ai_module` when running the CLI | Not in repo root | Run `python -m ai_module.run` from the repository root |
| Frontend shows *Network Error* | Backend not running / wrong `VITE_API_URL` | Start backend; check `.env`; restart `npm run dev` after editing `.env` |
| CORS error in browser console | Origin not allowed | Add it to `CORS_ORIGINS` and restart backend |
| `401 Invalid API key` from AI module | Key mismatch | Set the same `AI_API_KEY` for backend and AI module |
| `429 Too Many Requests` on login | Rate limit (5/min) | Wait one minute |
| `pymysql.err.OperationalError (1045)` | Wrong MySQL user/password | Check `DATABASE_URL`, URL-encode special chars |
| `(2003) Can't connect to MySQL server` | MySQL service not running / port | `net start MySQL80` (Windows) / `sudo systemctl start mysql` |
| `cryptography package is required for sha256_password or caching_sha2_password` | MySQL 8 auth plugin | `pip install cryptography` (already in requirements) |
| Port 8000 / 5173 already in use | Another process | `uvicorn ... --port 8001` and update `VITE_API_URL`; or kill the process (`netstat -ano | findstr 8000`) |
| Charts empty | Seed disabled or DB not empty but stale | Delete `backend/tollvision.db` and restart (dev only) |
| EasyOCR very slow | CPU-only inference | Use GPU, smaller input, or OCR every k-th frame |
| `cv2.imshow` error with `--show` | `opencv-python-headless` installed | `pip uninstall opencv-python-headless && pip install opencv-python` |
| WebSocket not connecting behind nginx | Missing upgrade headers | Use the provided `nginx.conf` (`Upgrade`/`Connection` headers) |
