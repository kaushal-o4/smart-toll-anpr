# Shared Build Contract — Smart Barrier-Free Toll & Speed Enforcement (ANPR)

Project codename: **TollVision**. Root: `C:\Users\skaus\Desktop\smart-toll-anpr\`
All agents MUST follow this file so the pieces integrate. Do not change names here without the integrator.

## Folder layout
```
smart-toll-anpr/
  backend/            FastAPI app (agent: backend)
    app/main.py, app/core/, app/db/, app/models/, app/schemas/, app/repositories/,
    app/services/, app/api/v1/routes/, app/utils/, tests/, requirements.txt, Dockerfile, .env.example
  ai_module/          CV pipeline (agent: ai)  -> importable package `ai_module`
  frontend/           React + Vite (agent: frontend)
  database/           schema.sql (MySQL 8), seed.sql (agent: backend)
  docs/               all documentation (agent: docs)
  docker/             docker-compose.yml + nginx.conf (agent: backend)
  README.md           (agent: docs)
```

## Environment facts
- Python 3.15 local (no torch wheels likely). Node 22. No Docker, no MySQL installed locally.
- DB: MySQL 8 is the production target (`mysql+pymysql://...`). `DATABASE_URL` env var; if unset, fall back to `sqlite:///./tollvision.db` so it runs locally. Use SQLAlchemy 2.x ORM only (no raw string SQL -> SQL-injection safe).
- AI: ultralytics/easyocr/opencv imported lazily; if unavailable, `ai_module` runs in **SIMULATION mode** that generates realistic detections (Indian plates, vehicle classes, speeds) so the whole system demos end-to-end.

## Business rules
- Speed limit default **30 km/h** (setting `SPEED_LIMIT_KMPH`). Overspeed fine: ₹500 base + ₹100 per km/h above limit, cap ₹5000.
- Toll tariff by vehicle type (₹): BIKE 0 (exempt), CAR 65, SUV 95, AUTO_RICKSHAW 35, BUS 220, TRUCK 330, EMERGENCY 0 (exempt).
- Tax: 18% GST on toll. total = toll + tax + fine (fine only if attached at that pass).
- Deduct from FASTag balance first; if insufficient, from wallet; if both insufficient → transaction status `PENDING` + notification.
- Indian plate regex (after cleanup: uppercase, strip spaces/hyphens, fix OCR confusions O↔0, I↔1, S↔5, B↔8 by position): `^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$` plus BH-series `^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$`.
- Duplicate plate: same plate seen at two different cameras/lanes within 10 s, or vehicle type mismatching registration → violation `DUPLICATE_PLATE`.
- Blacklisted / stolen vehicle pass → violation + HIGH severity notification.
- Unregistered plate → transaction PENDING, owner "UNKNOWN", notification.

## Enums (string values, exact)
- Role: `ADMIN`, `OPERATOR`
- VehicleType code: `CAR`, `SUV`, `TRUCK`, `BUS`, `BIKE`, `AUTO_RICKSHAW`, `EMERGENCY`
- TransactionStatus: `SUCCESS`, `PENDING`, `FAILED`
- PaymentMethod: `FASTAG`, `WALLET`, `CASH`, `UPI`, `PENDING`
- ViolationType: `OVERSPEED`, `DUPLICATE_PLATE`, `BLACKLISTED`, `STOLEN`, `MANUAL`
- FineStatus: `UNPAID`, `PAID`, `WAIVED`
- CameraStatus: `ONLINE`, `OFFLINE`, `MAINTENANCE`
- Severity: `LOW`, `MEDIUM`, `HIGH`
- WalletTxnType: `RECHARGE`, `DEBIT`, `REFUND`

## Tables (snake_case, all have `id` PK int autoincrement, `created_at`)
users(id, full_name, email UNIQUE, username UNIQUE, hashed_password, role, is_active, phone, last_login, created_at, updated_at)
vehicle_types(id, code UNIQUE, name, toll_amount DECIMAL(10,2), is_exempt)
vehicles(id, vehicle_number UNIQUE idx, owner_name, owner_phone, owner_email, vehicle_type_id FK, model, manufacturer, color, rc_number UNIQUE, fastag_id UNIQUE, fastag_balance DECIMAL, insurance_number, insurance_expiry DATE, registration_date DATE, is_blacklisted, is_stolen, created_at, updated_at)
wallets(id, vehicle_id FK UNIQUE, balance DECIMAL, updated_at)  + wallet_transactions(id, wallet_id FK, type, amount, balance_after, reference, created_at)
cameras(id, code UNIQUE, name, location, lane, status, fps, resolution, stream_url, last_heartbeat, created_at)
transactions(id, txn_id UNIQUE (e.g. "TXN20261202-000123"), vehicle_id FK NULL, vehicle_number idx, owner_name, vehicle_type_code, camera_id FK, toll_amount, tax_amount, fine_amount, total_amount, payment_method, status, balance_after, speed_kmph, plate_image_path, vehicle_image_path, confidence, qr_code (data string), created_at idx)
violations(id, violation_id UNIQUE ("VIO..."), vehicle_id FK NULL, vehicle_number idx, type, description, speed_kmph NULL, speed_limit NULL, fine_amount, status, severity, evidence_image_path, camera_id FK, transaction_id FK NULL, created_at idx, paid_at NULL)
notifications(id, title, message, type ("INFO","WARNING","ALERT","SUCCESS"), severity, is_read, user_id FK NULL (null = broadcast), link, created_at)
logs(id, user_id FK NULL, action, entity, entity_id, details, ip_address, created_at idx)   (audit log)
reports(id, name, report_type ("DAILY","WEEKLY","MONTHLY","REVENUE","VIOLATION","VEHICLE"), format ("PDF","EXCEL","CSV"), date_from, date_to, file_path, generated_by FK users, created_at)
settings(id, key UNIQUE, value)  — SPEED_LIMIT_KMPH, GST_PERCENT, PLAZA_NAME, OVERSPEED_BASE_FINE, OVERSPEED_PER_KMPH

## REST API — base `/api/v1`, JSON, JWT Bearer. Swagger at `/docs`.
Pagination: query `page` (1-based), `page_size` (default 10, max 100), `search`, `sort_by`, `sort_order` (asc|desc).
Paginated response: `{ "items": [...], "total": int, "page": int, "page_size": int, "pages": int }`
Errors: `{ "detail": "message" }` with proper status codes.

Auth
- POST /auth/login  body {username, password, remember_me} → {access_token, refresh_token, token_type:"bearer", expires_in, user:{id, full_name, username, email, role}}  (username field accepts username or email). remember_me → 7-day token else 8h. Rate limited 5/min/IP.
- POST /auth/refresh {refresh_token} → same shape
- POST /auth/forgot-password {email} → {message} (mock: logs reset token, returns generic message)
- POST /auth/reset-password {token, new_password} → {message}
- GET  /auth/me → user
- POST /auth/logout → {message}

Dashboard
- GET /dashboard/stats → {today_vehicles, today_revenue, today_transactions, today_violations, overspeed_today, active_cameras, total_cameras, pending_payments, revenue_change_pct, vehicles_change_pct}
- GET /dashboard/revenue-chart?days=7 → [{date:"2026-11-26", revenue, transactions}]
- GET /dashboard/hourly-traffic → [{hour:0..23, vehicles}] (today)
- GET /dashboard/vehicle-distribution → [{type:"CAR", name:"Car", count}]
- GET /dashboard/recent-transactions?limit=8 → [Transaction]
- GET /dashboard/alerts?limit=6 → [Notification]

Vehicles (operator read, admin write)
- GET /vehicles (paginated, filters: vehicle_type, is_blacklisted, is_stolen) ; GET /vehicles/{id} ; GET /vehicles/by-number/{vehicle_number}
- POST /vehicles ; PUT /vehicles/{id} ; DELETE /vehicles/{id} (admin)
- POST /vehicles/{id}/blacklist {is_blacklisted:bool, reason} ; POST /vehicles/{id}/stolen {is_stolen:bool}
- GET /vehicle-types ; PUT /vehicle-types/{id} {toll_amount} (admin)
Vehicle JSON: {id, vehicle_number, owner_name, owner_phone, owner_email, vehicle_type:{id,code,name,toll_amount}, model, manufacturer, color, rc_number, fastag_id, fastag_balance, wallet_balance, insurance_number, insurance_expiry, registration_date, is_blacklisted, is_stolen, created_at}

Transactions
- GET /transactions (paginated; filters status, payment_method, vehicle_type, date_from, date_to)
- GET /transactions/{id} ; GET /transactions/{id}/receipt → receipt JSON incl. qr_code data; GET /transactions/{id}/receipt.pdf → PDF with QR
- POST /transactions/{id}/settle {payment_method:"CASH"|"UPI"} → marks pending as SUCCESS
- POST /transactions/{id}/email-receipt → {message} (mock email, logged)
Transaction JSON: {id, txn_id, vehicle_number, owner_name, vehicle_type_code, camera:{id,code,name}|null, toll_amount, tax_amount, fine_amount, total_amount, payment_method, status, balance_after, speed_kmph, confidence, plate_image_url, vehicle_image_url, created_at}

Violations
- GET /violations (paginated; filters type, status, severity, date_from, date_to)
- GET /violations/{id} ; POST /violations (manual fine: {vehicle_number, type:"MANUAL", description, fine_amount, severity})
- POST /violations/{id}/pay {payment_method} ; POST /violations/{id}/waive {reason} (admin)
Violation JSON: {id, violation_id, vehicle_number, owner_name, type, description, speed_kmph, speed_limit, fine_amount, status, severity, evidence_image_url, camera:{...}|null, created_at, paid_at}

Wallet
- GET /wallets (paginated: vehicle_number, owner_name, fastag_balance, wallet_balance, updated_at)
- GET /wallets/{vehicle_id}/history (paginated wallet_transactions)
- POST /wallets/{vehicle_id}/recharge {amount, target:"WALLET"|"FASTAG", method:"UPI"|"CASH"|"CARD"} → {wallet_balance, fastag_balance}

Cameras
- GET /cameras ; GET /cameras/{id} ; POST /cameras (admin) ; PUT /cameras/{id} ; DELETE /cameras/{id} (admin)
- POST /cameras/{id}/heartbeat {fps, status}
- GET /cameras/{id}/snapshot → image/jpeg (latest annotated frame or generated placeholder)
- GET /cameras/{id}/stream → multipart/x-mixed-replace MJPEG of annotated frames (simulation draws synthetic road + boxes)

Detection / AI ingestion (core flow)
- POST /detections/event  (called by ai_module; auth: header `X-API-Key: <AI_API_KEY>` OR admin JWT)
  body {camera_code, vehicle_number_raw, vehicle_class ("car","bus","truck","motorcycle","auto_rickshaw","emergency","suv"), confidence, plate_confidence, speed_kmph, timestamp ISO, plate_image_b64?:str, vehicle_image_b64?:str}
  → runs full toll pipeline (validate plate, classify, deduct, fine, duplicate/blacklist checks, notifications, log) → {transaction: Transaction|null, violations:[Violation], plate_valid:bool, normalized_plate:str, message}
- POST /detections/simulate {count:1..20, camera_code?} → generates N synthetic events through the same pipeline (for demo button)
- POST /detections/upload (multipart image file + camera_code) → runs ai_module on the image (or simulation) → same as /event
- GET  /detections/live?limit=20 → recent detection events (for Live Camera page feed)

Reports
- GET /reports (paginated history) ; POST /reports/generate {report_type, format, date_from, date_to} → {id, download_url}
- GET /reports/{id}/download → file (PDF via reportlab, EXCEL via openpyxl, CSV)

Analytics
- GET /analytics/overview?days=30 → {revenue_by_day:[{date,revenue}], violations_by_type:[{type,count}], speed_distribution:[{bucket:"0-10",count}...], top_vehicles:[{vehicle_number,passes,total_paid}], peak_hours:[{hour,vehicles}]}
- GET /analytics/heatmap?days=7 → [{day:"Mon", hour:0..23, count}] (7x24)
- GET /analytics/predictions?days_ahead=7 → {revenue:[{date, predicted, lower, upper}], traffic:[{date, predicted_vehicles}], method:"linear-regression+weekday-seasonality"}  (numpy/pandas, no sklearn needed)

Users (admin)
- GET /users (paginated, filter role) ; POST /users {full_name,email,username,password,role,phone} ; PUT /users/{id} ; DELETE /users/{id} (cannot delete self) ; POST /users/{id}/toggle-active
- GET /users/permissions → role→permissions matrix (static)

Notifications
- GET /notifications?unread_only= (paginated) ; POST /notifications/{id}/read ; POST /notifications/read-all ; GET /notifications/unread-count → {count}
- WebSocket `/api/v1/ws/notifications?token=<jwt>` pushes {event:"notification"|"transaction"|"violation", data:{...}} on every new event (real-time).
- SMS mock: service `sms_service.send(phone, text)` logs to `logs` table + console.

Logs (admin)
- GET /logs (paginated; filter action, user_id, date range)

Settings
- GET /settings → {key:value} ; PUT /settings (admin) {key:value,...}

Health: GET /health → {status:"ok", db:"ok", ai_mode:"simulation"|"yolov8"}

Static media: backend serves `/media/...` (evidence/plate images saved under `backend/media/`).

## Seed data (backend creates on startup if empty AND in database/seed.sql)
- Users: admin / Admin@123 (ADMIN), operator / Operator@123 (OPERATOR), plus 1 more operator.
- 7 vehicle types per tariff above. 4 cameras: CAM-01 "Entry Lane 1" ONLINE 30fps 1920x1080, CAM-02 "Entry Lane 2" ONLINE, CAM-03 "Speed Zone A" ONLINE, CAM-04 "Exit Lane" OFFLINE.
- ~60 vehicles with realistic Indian plates (MH12AB1234 style, mixed states), owners, models; 3 blacklisted, 2 stolen; a few low balance.
- ~30 days of historical transactions (~80–200/day with hourly peaks 8–10am & 5–8pm) and violations (~8% overspeed), notifications, logs — so charts look real.

## Frontend
React 18 + Vite + Tailwind 3 + shadcn-style components (hand-written in src/components/ui using Radix + class-variance-authority) + Framer Motion + React Router 6 + Axios + @tanstack/react-query + Recharts + lucide-react + sonner (toasts).
`VITE_API_URL` default `http://localhost:8000/api/v1`. Dev server port 5173. Backend CORS allows it.
Pages: Login, ForgotPassword, ResetPassword, Dashboard, LiveCamera, Vehicles, Transactions, Violations, Wallet, Reports, Analytics, Users (admin), Settings, Logs (admin), Notifications, NotFound.

## Ports
backend 8000, frontend 5173. AI module CLI: `python -m ai_module.run --source <video|webcam|sim> --camera CAM-01 --api http://localhost:8000/api/v1`.
