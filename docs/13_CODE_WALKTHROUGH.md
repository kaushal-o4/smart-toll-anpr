# Code Walkthrough

File-by-file guide to the TollVision codebase: what each file does and its key functions/classes. Written from the source tree as it stood when the documentation was finalised; items marked **(planned)** were specified in `CONTRACT.md` but not yet present at that time.

```
smart-toll-anpr/
├── ai_module/    camera-side CV agent (Python package)
├── backend/      FastAPI application
├── frontend/     React SPA
├── database/     schema.sql, seed.sql                (planned)
├── docker/       docker-compose.yml, nginx.conf      (planned)
└── docs/         documentation
```

---

## 1. Request path: one vehicle, end to end

Read the files in this order to follow a vehicle from camera to dashboard:

1. `ai_module/run.py` → `main()` parses CLI args, builds `ANPRPipeline` and `TollApiClient`, then calls `run_video()` or `run_simulation()`.
2. `ai_module/pipeline.py` → `ANPRPipeline.process_frame()`: detector → classifier → tracker → speed estimator → plate detector/reader → `_build_event()`.
3. `ai_module/api_client.py` → `TollApiClient.send_event()` POSTs to `/api/v1/detections/event` with `X-API-Key`.
4. `backend/app/api/v1/routes/detections.py` → `ingest_event()` (auth via `deps.ai_or_admin`).
5. `backend/app/services/toll_service.py` → `process_detection()`: the toll engine.
6. `backend/app/services/realtime.py` → events queued and broadcast after the DB commit.
7. `frontend/src/context/RealtimeContext.jsx` receives the WebSocket message → invalidates react-query caches → `pages/Dashboard.jsx` re-renders.

---

## 2. AI module (`ai_module/`)

| File | Purpose | Key functions / classes |
|---|---|---|
| `__init__.py` | Package marker and short description. | — |
| `config.py` | Every tunable in one dataclass; reads `TOLLVISION_API`, `AI_API_KEY`, `SPEED_LIMIT_KMPH` from env. Defines the 7 event class names, COCO id → class map (2 car, 3 motorcycle, 5 bus, 7 truck). | `AIConfig` (line positions `line1_y=0.45`, `line2_y=0.75`, `line_distance_m=10`, thresholds, tracker params, heuristic thresholds), `line_pixels()`, `ppm()` |
| `detector.py` | YOLOv8 vehicle detection; `ultralytics` imported lazily. Optional custom models for autos/emergency vehicles. | `VehicleDetector.load()`, `.detect(frame)` → list of `{bbox, class_name, confidence}` |
| `classifier.py` | Converts COCO classes into the project's 7 classes using box area fraction, aspect ratio and a beacon-light colour check. | `beacon_light_fraction(crop)`, `VehicleClassifier.classify(base_class, bbox, frame_shape, crop)` |
| `tracker.py` | numpy-only multi-object tracker: greedy matching on IoU, falling back to centroid distance; tracks expire after `max_missed` frames. | `iou()`, `centroid()`, `Track`, `CentroidTracker.update()` |
| `speed_estimator.py` | Two-virtual-line speed with linearly interpolated crossing times; works in both directions; instantaneous speed for overlay. | `crossing_time()`, `two_line_speed(d, t1, t2)`, `SpeedEstimator.update()` |
| `plate_detector.py` | Plate localisation in a vehicle crop: optional plate YOLO weights, else contour search (aspect 2–6, size limits, scoring). | `PlateDetector.detect()`, `.candidate_boxes()`, `.detect_contours()` |
| `plate_reader.py` | OCR: upscale, bilateral filter, CLAHE, Otsu; EasyOCR (lazy) with alphanumeric allow-list. | `preprocess_plate()`, `PlateReader.load()`, `.read(plate_img)` → `(text, confidence)` |
| `plate_validator.py` | Cleanup, positional OCR-confusion correction, standard + BH regex, Indian state-code check, pretty formatting. | `clean_plate()`, `normalize_plate()`, `is_valid_plate()`, `validate_plate()` → `{normalized, is_valid, ...}`, `format_plate()` |
| `pipeline.py` | Orchestrates the stages; decides mode (`auto` / `yolov8` / `simulation`) using `heavy_deps_available()`; builds contract-shaped events; also processes single uploaded images. | `ANPRPipeline.process_frame()`, `.process_image()`, `.simulate_event()`, `.read_plate()`, `encode_jpeg_b64()` |
| `simulator.py` | Synthetic traffic: realistic plates (state/RTO/series, BH), OCR-style noise, class distribution, speeds (mean 22 km/h, σ 7), and rendered road frames / plate images (OpenCV or Pillow fallback). | `TrafficSimulator.random_plate()`, `.add_ocr_noise()`, `.generate_event()`, `.render_frame()`, `.render_plate()` |
| `annotator.py` | Draws boxes, IDs, plate text, speed (red above limit) and the two lines on frames. | `draw_lines()`, `annotate()` |
| `api_client.py` | HTTP client (`requests`, lazy) with retries, back-off, a short circuit-breaker and an in-memory/optional on-disk offline queue. | `TollApiClient.send_event()`, `.flush_queue()`, `.heartbeat()`, `.health()` |
| `run.py` | CLI (`python -m ai_module.run`): `--source sim|webcam|<index>|<file>`, `--camera`, `--api`, `--api-key`, `--interval`, `--mode`, `--show`, `--duration`, `--max-events`, `--known-plates`, `--no-send`, `--seed`, `--speed-limit`. | `parse_args()`, `run_simulation()`, `run_video()`, `main()` |
| `evaluate.py` | Accuracy evaluation for the report: exact-match, character accuracy (Levenshtein), valid-format rate, latency; raw vs corrected. | `levenshtein()`, `char_accuracy()`, `evaluate_simulation()`, `evaluate_images()`, `main()` |
| `tests/` | pytest suites: `test_plate_validator.py`, `test_speed_estimator.py`, `test_tracker.py`, `test_simulator.py`, `test_api_and_eval.py`, `test_pipeline_cv.py` (fake detector/OCR; needs OpenCV), `conftest.py` (puts repo root on `sys.path`). | — |

---

## 3. Backend (`backend/`)

### 3.1 Entry point
| File | Purpose |
|---|---|
| `app/main.py` | App factory `create_app()`: logging, CORS, exception handlers, static `/media`, includes the v1 router under `/api/v1`, defines `GET /health` (also `/api/v1/health`) returning DB status and `ai_mode`. `lifespan()` runs `init_db()` on startup. Run with `uvicorn app.main:app`. |
| `requirements.txt` | Pinned dependencies (FastAPI, SQLAlchemy, PyMySQL, PyJWT, bcrypt, numpy, pandas, reportlab, openpyxl, qrcode, Pillow, pytest, httpx). AI stack intentionally optional. |

### 3.2 `app/core/` — cross-cutting
| File | Purpose / key items |
|---|---|
| `config.py` | `Settings` (pydantic-settings) — every env var with defaults (DB URL with SQLite fallback, JWT, `AI_API_KEY`, CORS, seeding, business defaults, media/report dirs); `settings` singleton. |
| `enums.py` | String enums matching the contract: `Role`, `VehicleTypeCode`, `TransactionStatus`, `PaymentMethod`, `ViolationType`, `FineStatus`, `CameraStatus`, `Severity`, `WalletTxnType`, `NotificationType`, `ReportType`, `ReportFormat`; detector-class → vehicle-type map. |
| `security.py` | `hash_password()` / `verify_password()` (bcrypt); `create_access_token()`, `create_refresh_token()`, `create_reset_token()`, `decode_token()`, `revoke_token()` (PyJWT, HS256). |
| `rate_limit.py` | In-memory sliding-window `RateLimiter`; login limiter (5/min/IP). |
| `exceptions.py` | Domain errors (`BadRequestError`, `AuthError`, `PermissionDeniedError`, `NotFoundError`, `ConflictError`, `RateLimitError`) and `register_exception_handlers()` producing `{"detail": ...}`. |
| `logging_config.py` | `setup_logging()`, `get_logger()`. |

### 3.3 `app/db/` — persistence setup
| File | Purpose |
|---|---|
| `session.py` | `build_engine()` — SQLite (with `check_same_thread=False`) or MySQL (pool pre-ping); `SessionLocal`. |
| `base.py` | Declarative `Base`, `IdMixin`, `CreatedAtMixin`. |
| `init_db.py` | `init_db()` — `create_all()` then seed if users/history missing and `SEED_ON_STARTUP`. |
| `seed_data.py` | Static reference data (users, vehicle types, cameras, owners/models) shared with `database/seed.sql`. |
| `seeder.py` | Deterministic demo data (seeded RNG): `seed_reference()`, `seed_history()` (30 days of transactions with peak hours, ~8 % overspeed), `seed_all()`. |

### 3.4 `app/models/` — ORM entities (tables in [03_DATABASE.md](03_DATABASE.md))
| File | Classes |
|---|---|
| `user.py` | `User` |
| `vehicle.py` | `VehicleType`, `Vehicle`, `Wallet`, `WalletTransaction` |
| `camera.py` | `Camera` |
| `transaction.py` | `Transaction`, `Violation` |
| `system.py` | `Notification`, `AuditLog` (table `logs`), `Report`, `Setting` |

### 3.5 `app/schemas/` — Pydantic request/response models
| File | Main schemas |
|---|---|
| `common.py` | `ORMModel`, `Page[T]` (pagination envelope), `Message`, `CountOut`, `PageParams` |
| `auth.py` | `LoginRequest`, `RefreshRequest`, `ForgotPasswordRequest`, `ResetPasswordRequest`, `TokenResponse`, `UserOut`, `UserCreate`, `UserUpdate` (password-strength validator) |
| `vehicle.py` | `VehicleOut`, `VehicleCreate`, `VehicleUpdate`, `VehicleTypeOut/Update`, `BlacklistRequest`, `StolenRequest`, `WalletOut`, `WalletTxnOut`, `RechargeRequest/Response` |
| `transaction.py` | `CameraOut/Create/Update`, `HeartbeatRequest`, `TransactionOut`, `ReceiptOut`, `SettleRequest`, `ViolationOut`, `ManualViolationCreate`, `PayFineRequest`, `WaiveRequest`, `DetectionEvent`, `DetectionResult`, `SimulateRequest`, `LiveDetection` |
| `misc.py` | Dashboard, analytics, heat-map, prediction, report, notification, log and settings schemas |

### 3.6 `app/repositories/` — data access
| File | Purpose |
|---|---|
| `base.py` | `paginate()` (count + offset/limit + `pages`), generic `BaseRepository` (get, get_by, add, delete, list with search/sort). |
| `repos.py` | One repository per aggregate (`UserRepository`, `VehicleRepository.by_number()`, `TransactionRepository`, `ViolationRepository`, …) and `day_bounds()`. All queries via SQLAlchemy expressions — no raw SQL strings. |

### 3.7 `app/services/` — business logic
| File | Responsibility / key functions |
|---|---|
| `toll_service.py` | **Core engine.** `process_detection()` — camera lookup, plate normalisation (invalid → notification, no transaction), evidence images, vehicle lookup, blacklist/stolen/duplicate (`_types_compatible()`, CAR↔SUV compatible) checks, `compute_charges()` (toll + GST + fine), FASTag → wallet → PENDING, notifications/SMS, audit log, single commit, WebSocket events. `build_qr()` builds the receipt QR payload. |
| `fine_service.py` | `overspeed_fine()` (₹500 + ₹100 × ⌈excess⌉, cap ₹5 000; severity by excess), `create_violation()`, `create_manual()`, `pay()`, `waive()`, list/get. |
| `plate_service.py` | Server-side plate normalisation/validation (`normalize_plate()` → `PlateResult`), mirroring the AI module's rules. |
| `wallet_service.py` | `ensure_wallet()`, `debit_wallet()`, `recharge()` (WALLET or FASTAG), history listing. |
| `transaction_service.py` | List/get, `receipt()`, `receipt_pdf()` (reportlab + QR PNG), `settle()`, `email_receipt()`. |
| `vehicle_service.py` | Search/CRUD with plate normalisation, `set_flag()` (blacklist/stolen), tariff updates. |
| `camera_service.py` | Camera CRUD, `heartbeat()`, in-memory live detection feed (`record_live()`, `live_feed()`), `snapshot()`, `mjpeg_stream()` generator. |
| `ai_bridge.py` | Lazy bridge to `ai_module` (adds repo root to `sys.path`); `ai_mode()`, `generate_event()`, `render_frame()`, `render_plate()`, `process_image()`; `FallbackSimulator` if the package can't be imported. |
| `analytics_service.py` | Dashboard KPIs and charts, `overview()`, `heatmap()`, `predictions()` via `_forecast()` (numpy linear regression + weekday seasonality + residual band). |
| `report_service.py` | `generate()` → collects data, writes CSV / Excel (openpyxl) / PDF (reportlab), records `Report`; `file_for()` for download. |
| `notification_service.py` | `notify()` (DB row + real-time event), list, unread count, mark read. |
| `realtime.py` | `ConnectionManager` for WebSockets; `queue_event()` stores events on the session and publishes them **after commit** (dropped on rollback), so clients never see uncommitted data. |
| `auth_service.py` | `login()` (username or e-mail, rate limit, last_login, audit), `refresh()`, `logout()`, `forgot_password()` (generic reply; token logged), `reset_password()`. |
| `user_service.py` | User CRUD (cannot delete self), `toggle_active()`, `permissions_matrix()`. |
| `settings_service.py` | `TollRules` dataclass from DB `settings` (fallback to env), `get_rules()`, `update()`. |
| `audit_service.py` | `log_action()` writes to `logs`; `list_logs()`. |
| `sms_service.py`, `email_service.py` | Mock gateways — log to console and audit log. |

### 3.8 `app/api/` — HTTP layer
| File | Purpose |
|---|---|
| `deps.py` | `get_db()`, `client_ip()`, `get_current_user()` (Bearer JWT), `require_role()` / staff & admin dependencies, `ai_or_admin()` (X-API-Key or admin JWT), `page_params()`. |
| `v1/router.py` | Aggregates all routers (plus the WebSocket router) under `/api/v1`. |
| `v1/routes/auth.py` | login, refresh, forgot/reset password, me, logout |
| `v1/routes/dashboard.py` | stats, revenue-chart, hourly-traffic, vehicle-distribution, recent-transactions, alerts |
| `v1/routes/vehicles.py` | vehicles CRUD, by-number, blacklist, stolen, vehicle-types |
| `v1/routes/transactions.py` | list, detail, receipt (JSON/PDF), settle, email-receipt |
| `v1/routes/violations.py` | list, detail, manual create, pay, waive |
| `v1/routes/wallets.py` | list, history, recharge |
| `v1/routes/cameras.py` | CRUD, heartbeat, snapshot, MJPEG stream (`stream_auth()` — optional `?token=` when `STREAM_REQUIRE_AUTH`) |
| `v1/routes/detections.py` | `ingest_event()`, `simulate()`, `upload()` (async, multipart), `live()` |
| `v1/routes/reports.py` | list, generate, download |
| `v1/routes/analytics.py` | overview, heatmap, predictions |
| `v1/routes/users.py` | permissions, CRUD, toggle-active |
| `v1/routes/notifications.py` | list, unread-count, read, read-all, `ws_notifications()` WebSocket (closes with 1008 on bad token) |
| `v1/routes/system.py` | audit logs, settings GET/PUT |

### 3.9 `app/utils/`
| File | Purpose |
|---|---|
| `ids.py` | `business_code()` → `TXN20261202-000123`, `VIO…`; `temp_code()` placeholder before flush. |
| `media.py` | `save_b64_image()`, `save_bytes()`, `media_url()` for evidence under `backend/media`. |
| `dates.py` | `start_of()`, `end_exclusive()` for date-range filters. |

### 3.10 Other backend items
- `backend/tests/` — pytest suite for API and services (in progress at time of writing; only the package marker existed).
- `backend/.env.example`, `backend/Dockerfile` — **(planned)** per contract.
- `backend/media/`, `backend/generated_reports/` — runtime output directories.

---

## 4. Frontend (`frontend/`)

### 4.1 Tooling
| File | Purpose |
|---|---|
| `package.json` | Scripts `dev`, `build`, `preview`, `lint`; dependencies (React 18, Router 6, react-query 5, Axios, Radix, Recharts, Framer Motion, sonner, qrcode.react, Tailwind 3). |
| `vite.config.js` | React plugin, `@` → `src` alias, port 5173, manual chunks (react / charts / motion). |
| `tailwind.config.js`, `postcss.config.js`, `src/index.css` | Theme tokens as CSS variables (HSL) for dark/light switching; shadcn-style colour names. |
| `eslint.config.js` | Lint rules (React, hooks, refresh). |
| `.env.example` | `VITE_API_URL` (dev `http://localhost:8000/api/v1`, Docker `/api/v1`). |
| `Dockerfile`, `nginx.conf` | Multi-stage build (Node → nginx); nginx serves SPA with fallback, proxies `/api/` (incl. WebSocket upgrade, unbuffered MJPEG) and `/media/` to `backend:8000`. |
| `index.html`, `public/favicon.svg` | HTML shell and icon. |

### 4.2 App shell
| File | Purpose |
|---|---|
| `src/main.jsx` | Mounts `<App/>` inside providers: QueryClient, Theme, Auth, Realtime, Tooltip, sonner `<Toaster/>`. |
| `src/App.jsx` | Route table with lazy-loaded pages; public routes `/login`, `/forgot-password`, `/reset-password`; protected routes `/dashboard`, `/live`, `/analytics`, `/vehicles`, `/transactions`, `/violations`, `/wallet`, `/reports`, `/users`*, `/logs`*, `/settings`, `/notifications`, 404 (* admin). |
| `src/context/AuthContext.jsx` | Current user, `login()` / `logout()`, token storage, `isAdmin`. |
| `src/context/RealtimeContext.jsx` | Single WebSocket to `/ws/notifications?token=`; on `transaction` / `violation` / `notification` events shows toasts and invalidates react-query caches; reconnects with back-off. |
| `src/context/ThemeContext.jsx` | Dark (default) / light theme persisted in localStorage. |
| `src/components/layout/` | `AppLayout` (sidebar + topbar + animated outlet), `Sidebar` (groups from `lib/nav.js`, collapsible, hides admin items), `Topbar` (mobile menu, title, plate search, theme toggle, bell, user menu), `NotificationBell`, `RouteGuards` (`RequireAuth`, `RequireAdmin`, guest-only), `AuthShell` (login layout), `Logo`. |

### 4.3 Data layer (`src/api/`)
| File | Purpose |
|---|---|
| `client.js` | Axios instance with `baseURL = VITE_API_URL`, Bearer token interceptor, 401 → refresh/logout handling, error-message extraction. |
| `helpers.js` | Generic react-query hooks/helpers (list queries with params, mutations with toast + invalidation). |
| `auth.js`, `dashboard.js` (10 s auto-refresh), `vehicles.js`, `transactions.js`, `violations.js`, `wallets.js`, `cameras.js` (stream/snapshot URLs, live feed, simulate, upload), `reports.js` (blob download), `analytics.js`, `users.js`, `notifications.js`, `system.js` (logs, settings, health) | One module per API group in [04_API_DOCUMENTATION.md](04_API_DOCUMENTATION.md). |

### 4.4 Reusable components
- `components/ui/*` — hand-written shadcn-style primitives on Radix + class-variance-authority: `button`, `card`, `badge`, `input`, `label` (+ `FormField`), `select` (`SimpleSelect`), `dialog`, `sheet`, `dropdown-menu`, `tabs`, `table`, `pagination`, `switch`, `tooltip` (`Tip`), `avatar`, `skeleton`, `separator`.
- `components/common/*` — `DataTable` (server-side pagination/sort used by all list pages), `StatCard`, `ChartCard`, `StatusBadge` (enum → colour), `ConfirmDialog` (optional reason), `PageHeader`, `EvidenceImage`, `DateRange`, `NotificationIcon`, `SimulateButton`, `States` (empty/error), `motion` (page transitions).
- `hooks/useTableState.js` — page, page size, debounced search, sort, filters → query params.
- `lib/constants.js` (contract enums + plate regex), `lib/format.js` (₹ en-IN currency, IST dates), `lib/nav.js` (sidebar config), `lib/utils.js` (`cn`, blob download, CSV export).

### 4.5 Pages (`src/pages/`)
| Page | What it does |
|---|---|
| `Login.jsx` | Username/e-mail + password, show/hide, remember-me, demo credentials hint; handles 401/429. |
| `ForgotPassword.jsx`, `ResetPassword.jsx` | Request reset (generic confirmation); set new password from `?token=` with strength check. |
| `Dashboard.jsx` | KPI cards, revenue trend (7/14/30 days), hourly traffic, vehicle-type donut, recent transactions, alerts, simulate button. |
| `LiveCamera.jsx` | Camera grid with status/FPS, large MJPEG/snapshot view, live detection feed, image upload. |
| `Vehicles.jsx` | Registry table with filters, create/edit modal with plate validation, blacklist/stolen, delete (admin). |
| `Transactions.jsx` | Ledger with filters, receipt modal with QR, PDF download, e-mail receipt, settle pending. |
| `Violations.jsx` | Filterable e-challan table, evidence viewer, pay, waive (admin, with reason), manual fine. |
| `Wallet.jsx` | Balance tiles, low-balance highlighting, recharge modal, history drawer. |
| `Reports.jsx` | Generate (type, format, range) + history with download. |
| `Analytics.jsx` | Revenue trend, violations by type, speed histogram with limit line, top vehicles, peak hours, heat-map, forecast with band. |
| `Users.jsx` | (Admin) users table, create/edit, toggle active, permission matrix. |
| `Settings.jsx` | Enforcement parameters, tariffs, camera management (admin edits; operator read-only). |
| `Logs.jsx` | (Admin) audit log with filters. |
| `Notifications.jsx` | Inbox with All/Unread, mark read / all read, live updates. |
| `NotFound.jsx` | 404 inside app shell or standalone. |

---

## 5. Database & Docker folders

| Path | Status | Content |
|---|---|---|
| `database/schema.sql` | (planned) | MySQL 8 DDL for the 12 tables — see [03_DATABASE.md](03_DATABASE.md) |
| `database/seed.sql` | (planned) | Reference + demo data equivalent to `app/db/seed_data.py` |
| `docker/docker-compose.yml` | (planned) | `mysql`, `backend`, `frontend` (and optional `ai`) services — see [07_DEPLOYMENT_GUIDE.md](07_DEPLOYMENT_GUIDE.md) |
| `docker/nginx.conf` | (planned) | Reverse-proxy config (an equivalent already exists at `frontend/nginx.conf`) |

---

## 6. Conventions worth noting in a viva
- **Contract-first:** enum strings, table names and endpoints come from `CONTRACT.md`, so three teams could build in parallel.
- **Lazy heavy imports:** `ultralytics`, `easyocr`, `cv2` are imported inside functions; failure → simulation, never a crash.
- **Defence in depth:** plates are validated in both the AI module and the backend.
- **Atomic pipeline:** a pass writes transaction, wallet debit, violations, notifications and audit log in one DB transaction; WebSocket events are published only after commit.
- **Money as `Decimal`** end-to-end, quantised to 2 places.
