# API Documentation

**Base URL:** `http://localhost:8000/api/v1` (production: `https://<your-backend>/api/v1`)
**Interactive docs:** Swagger UI at `http://localhost:8000/docs`, ReDoc at `/redoc`, OpenAPI JSON at `/openapi.json`
**Format:** JSON (UTF-8) unless noted. Timestamps ISO-8601. Money as numbers with 2 decimals.

---

## 1. Conventions

### 1.1 Authentication
| Mechanism | Header | Used by |
|---|---|---|
| JWT Bearer | `Authorization: Bearer <access_token>` | Frontend users (ADMIN / OPERATOR) |
| API key | `X-API-Key: <AI_API_KEY>` | AI module → `POST /detections/event`, `POST /cameras/{id}/heartbeat` |

Role legend used below: **Public**, **Any** (any logged-in user), **Admin**, **AI** (API key or admin JWT).

### 1.2 Pagination, search, sort
Query parameters for every list endpoint marked *paginated*:

| Param | Default | Notes |
|---|---|---|
| `page` | 1 | 1-based |
| `page_size` | 10 | max 100 |
| `search` | — | free-text (plate, owner, name…) |
| `sort_by` | `created_at` | any sortable column |
| `sort_order` | `desc` | `asc` \| `desc` |

Paginated response envelope:
```json
{ "items": [ ... ], "total": 245, "page": 1, "page_size": 10, "pages": 25 }
```

### 1.3 Errors
All errors return `{"detail": "message"}` (validation errors return FastAPI's list form under `detail`).

| Code | Meaning |
|---|---|
| 400 | Business rule violated (e.g. transaction not pending, cannot delete self) |
| 401 | Missing / invalid / expired token or API key |
| 403 | Authenticated but role not permitted |
| 404 | Resource not found |
| 409 | Duplicate unique value (vehicle number, username, e-mail, camera code) |
| 422 | Request body/query validation failed |
| 429 | Rate limit exceeded (login) |
| 500 | Unexpected server error |

### 1.4 Shared objects

**User**
```json
{ "id": 1, "full_name": "System Administrator", "username": "admin", "email": "admin@tollvision.in",
  "role": "ADMIN", "is_active": true, "phone": "9876500000", "last_login": "2026-12-02T09:14:03", "created_at": "2026-11-01T10:00:00" }
```

**Vehicle**
```json
{
  "id": 12, "vehicle_number": "MH12AB1234", "owner_name": "Rohan Patil",
  "owner_phone": "9822012345", "owner_email": "rohan.patil@example.com",
  "vehicle_type": { "id": 2, "code": "CAR", "name": "Car", "toll_amount": 65.0 },
  "model": "City", "manufacturer": "Honda", "color": "White",
  "rc_number": "RC-MH12-2019-004512", "fastag_id": "FT-34161FA820328EE8",
  "fastag_balance": 423.30, "wallet_balance": 150.00,
  "insurance_number": "INS-88213", "insurance_expiry": "2027-03-31", "registration_date": "2019-04-12",
  "is_blacklisted": false, "is_stolen": false, "created_at": "2026-11-01T10:00:00"
}
```

**Transaction**
```json
{
  "id": 5012, "txn_id": "TXN20261202-000123", "vehicle_number": "MH12AB1234", "owner_name": "Rohan Patil",
  "vehicle_type_code": "CAR", "camera": { "id": 1, "code": "CAM-01", "name": "Entry Lane 1" },
  "toll_amount": 65.0, "tax_amount": 11.70, "fine_amount": 0.0, "total_amount": 76.70,
  "payment_method": "FASTAG", "status": "SUCCESS", "balance_after": 423.30,
  "speed_kmph": 27.4, "confidence": 0.91,
  "plate_image_url": "/media/plates/TXN20261202-000123.jpg",
  "vehicle_image_url": "/media/vehicles/TXN20261202-000123.jpg",
  "created_at": "2026-12-02T09:31:22"
}
```

**Violation**
```json
{
  "id": 341, "violation_id": "VIO20261202-000045", "vehicle_number": "KA05MN4321", "owner_name": "Ananya Rao",
  "type": "OVERSPEED", "description": "Speed 46.0 km/h in 30 km/h zone",
  "speed_kmph": 46.0, "speed_limit": 30.0, "fine_amount": 2100.0,
  "status": "UNPAID", "severity": "MEDIUM", "evidence_image_url": "/media/evidence/VIO20261202-000045.jpg",
  "camera": { "id": 3, "code": "CAM-03", "name": "Speed Zone A" },
  "created_at": "2026-12-02T09:40:10", "paid_at": null
}
```

**Notification**
```json
{ "id": 77, "title": "Overspeed detected", "message": "KA05MN4321 at 46.0 km/h (limit 30)",
  "type": "WARNING", "severity": "MEDIUM", "is_read": false, "link": "/violations", "created_at": "2026-12-02T09:40:10" }
```

---

## 2. Health

### `GET /health` — Public
*(available both at server root `http://localhost:8000/health` and at `/api/v1/health`)*
```json
{ "status": "ok", "db": "ok", "ai_mode": "simulation" }
```
`ai_mode` is `"yolov8"` when ultralytics + easyocr are importable.

---

## 3. Authentication — `/auth`

### `POST /auth/login` — Public (rate-limited 5/min/IP)
Request:
```json
{ "username": "admin", "password": "Admin@123", "remember_me": false }
```
`username` accepts username **or** e-mail. Token lifetime: 8 h, or 7 days with `remember_me: true`.

Response `200`:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 28800,
  "user": { "id": 1, "full_name": "System Administrator", "username": "admin", "email": "admin@tollvision.in", "role": "ADMIN" }
}
```
Errors: `401 Invalid credentials`, `403 Account disabled`, `429 Too many login attempts`.

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin@123","remember_me":false}'
```

### `POST /auth/refresh` — Public
`{ "refresh_token": "<token>" }` → same shape as login. `401` if invalid/expired.

### `POST /auth/forgot-password` — Public
`{ "email": "operator@tollvision.in" }` → `200 { "message": "If the account exists, a reset link has been sent." }`
(Mock: reset token is written to the server log / audit log. Same message whether or not the e-mail exists — prevents user enumeration.)

### `POST /auth/reset-password` — Public
`{ "token": "<reset-token>", "new_password": "NewPass@123" }` → `{ "message": "Password updated" }`. `400` invalid/expired token.

### `GET /auth/me` — Any
Returns the **User** object.

### `POST /auth/logout` — Any
`{ "message": "Logged out" }` (stateless JWT — client discards token; logout is audit-logged).

---

## 4. Dashboard — `/dashboard` (Any)

| Method & path | Response |
|---|---|
| `GET /dashboard/stats` | `{"today_vehicles":142,"today_revenue":11842.6,"today_transactions":142,"today_violations":13,"overspeed_today":11,"active_cameras":3,"total_cameras":4,"pending_payments":6,"revenue_change_pct":8.4,"vehicles_change_pct":-2.1}` |
| `GET /dashboard/revenue-chart?days=7` | `[{"date":"2026-11-26","revenue":13250.4,"transactions":171}, ...]` |
| `GET /dashboard/hourly-traffic` | `[{"hour":0,"vehicles":2}, ... {"hour":23,"vehicles":4}]` (24 items, today) |
| `GET /dashboard/vehicle-distribution` | `[{"type":"CAR","name":"Car","count":812}, ...]` |
| `GET /dashboard/recent-transactions?limit=8` | `[Transaction, ...]` |
| `GET /dashboard/alerts?limit=6` | `[Notification, ...]` |

```bash
TOKEN=...   # from login
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/dashboard/stats
```

---

## 5. Vehicles & Vehicle Types

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/vehicles` | Any | Paginated. Filters: `vehicle_type` (code), `is_blacklisted`, `is_stolen`, `search` |
| GET | `/vehicles/{id}` | Any | Vehicle |
| GET | `/vehicles/by-number/{vehicle_number}` | Any | Lookup by plate (normalised) |
| POST | `/vehicles` | Admin | Create |
| PUT | `/vehicles/{id}` | Admin | Update (partial fields allowed) |
| DELETE | `/vehicles/{id}` | Admin | Delete → `204` / `{message}` |
| POST | `/vehicles/{id}/blacklist` | Admin | `{ "is_blacklisted": true, "reason": "Toll evasion" }` |
| POST | `/vehicles/{id}/stolen` | Admin | `{ "is_stolen": true }` |
| GET | `/vehicle-types` | Any | `[{"id":1,"code":"BIKE","name":"Bike","toll_amount":0,"is_exempt":true}, ...]` |
| PUT | `/vehicle-types/{id}` | Admin | `{ "toll_amount": 70 }` |

**Create request**
```json
{
  "vehicle_number": "GJ01KL4455", "owner_name": "Meera Shah", "owner_phone": "9898012345",
  "owner_email": "meera@example.com", "vehicle_type_id": 3, "model": "XUV700", "manufacturer": "Mahindra",
  "color": "Black", "rc_number": "RC-GJ01-2023-1122", "fastag_id": "FT-9A21C0D3", "fastag_balance": 1000,
  "insurance_number": "INS-55120", "insurance_expiry": "2027-06-30", "registration_date": "2023-01-15"
}
```
Response `201` → Vehicle. Errors: `409 Vehicle number already exists`, `422 Invalid Indian plate format`.

```bash
curl -X POST http://localhost:8000/api/v1/vehicles -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d @vehicle.json
curl "http://localhost:8000/api/v1/vehicles?page=1&page_size=20&search=MH12&is_blacklisted=false" \
  -H "Authorization: Bearer $TOKEN"
```

---

## 6. Transactions — `/transactions`

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/transactions` | Any | Paginated. Filters: `status`, `payment_method`, `vehicle_type`, `date_from`, `date_to` (YYYY-MM-DD) |
| GET | `/transactions/{id}` | Any | Transaction |
| GET | `/transactions/{id}/receipt` | Any | Receipt JSON |
| GET | `/transactions/{id}/receipt.pdf` | Any | `application/pdf` with QR code |
| POST | `/transactions/{id}/settle` | Any | `{ "payment_method": "CASH" }` or `"UPI"` — only for `PENDING` |
| POST | `/transactions/{id}/email-receipt` | Any | Mock e-mail → `{ "message": "Receipt e-mailed to rohan.patil@example.com" }` |

**Receipt JSON**
```json
{
  "plaza_name": "TollVision Smart Plaza - NH48", "txn_id": "TXN20261202-000123",
  "date_time": "2026-12-02T09:31:22", "vehicle_number": "MH12AB1234", "vehicle_type": "CAR",
  "owner_name": "Rohan Patil", "lane": "CAM-01 Entry Lane 1",
  "toll_amount": 65.0, "tax_amount": 11.70, "gst_percent": 18, "fine_amount": 0.0, "total_amount": 76.70,
  "payment_method": "FASTAG", "status": "SUCCESS", "balance_after": 423.30, "speed_kmph": 27.4,
  "qr_code": "TOLLVISION|TXN20261202-000123|MH12AB1234|76.70|SUCCESS|20261202093122"
}
```
Settle errors: `400 Transaction is not pending`, `404`.

```bash
curl -X POST http://localhost:8000/api/v1/transactions/5013/settle -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"payment_method":"UPI"}'
curl -o receipt.pdf -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/v1/transactions/5012/receipt.pdf
```

---

## 7. Violations — `/violations`

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/violations` | Any | Paginated. Filters: `type`, `status`, `severity`, `date_from`, `date_to` |
| GET | `/violations/{id}` | Any | Violation |
| POST | `/violations` | Any | Manual fine |
| POST | `/violations/{id}/pay` | Any | `{ "payment_method": "UPI" }` → status `PAID`, `paid_at` set |
| POST | `/violations/{id}/waive` | Admin | `{ "reason": "Ambulance on duty" }` → status `WAIVED` |

**Manual fine request**
```json
{ "vehicle_number": "UP32GH7788", "type": "MANUAL", "description": "Lane indiscipline at plaza", "fine_amount": 1000, "severity": "LOW" }
```
Errors: `400 Violation already paid/waived`, `403` (waive by operator).

---

## 8. Wallets — `/wallets`

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/wallets` | Any | Paginated: `[{vehicle_id, vehicle_number, owner_name, fastag_balance, wallet_balance, updated_at}]` |
| GET | `/wallets/{vehicle_id}/history` | Any | Paginated wallet transactions `[{id, type, amount, balance_after, reference, created_at}]` |
| POST | `/wallets/{vehicle_id}/recharge` | Any | Recharge wallet or FASTag |

```json
// request
{ "amount": 500, "target": "FASTAG", "method": "UPI" }
// response
{ "wallet_balance": 150.0, "fastag_balance": 923.30 }
```
Errors: `422 amount must be > 0`, `404 Vehicle not found`.

---

## 9. Cameras — `/cameras`

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/cameras` | Any | List all |
| GET | `/cameras/{id}` | Any | Camera |
| POST | `/cameras` | Admin | `{code, name, location, lane, status, fps, resolution, stream_url}` |
| PUT | `/cameras/{id}` | Admin | Update |
| DELETE | `/cameras/{id}` | Admin | Delete |
| POST | `/cameras/{id}/heartbeat` | AI / Any | `{ "fps": 29.7, "status": "ONLINE" }` updates `last_heartbeat` |
| GET | `/cameras/{id}/snapshot` | Any* | `image/jpeg` latest annotated frame or generated placeholder |
| GET | `/cameras/{id}/stream` | Any* | `multipart/x-mixed-replace; boundary=frame` MJPEG |

\* Auth for snapshot/stream is optional by default so they work in `<img src>`; when `STREAM_REQUIRE_AUTH=true` a JWT is required, either as Bearer header or `?token=<jwt>` query parameter.

```json
{ "id": 1, "code": "CAM-01", "name": "Entry Lane 1", "location": "Plaza North Gantry", "lane": "L1",
  "status": "ONLINE", "fps": 30, "resolution": "1920x1080", "stream_url": null,
  "last_heartbeat": "2026-12-02T09:45:00", "created_at": "2026-11-01T10:00:00" }
```

---

## 10. Detections (AI ingestion) — `/detections`

### `POST /detections/event` — AI (`X-API-Key`) or Admin JWT
Request:
```json
{
  "camera_code": "CAM-03",
  "vehicle_number_raw": "KA 05 MN 432I",
  "vehicle_class": "car",
  "confidence": 0.93,
  "plate_confidence": 0.81,
  "speed_kmph": 46.0,
  "timestamp": "2026-12-02T09:40:10+05:30",
  "plate_image_b64": "/9j/4AAQSkZJRgABAQ...",
  "vehicle_image_b64": null
}
```
`vehicle_class` ∈ `car, suv, bus, truck, motorcycle, auto_rickshaw, emergency`.

Processing: normalise (`KA05MN432I` → `KA05MN4321`, I→1 in the final digit block) → validate regex → lookup vehicle → blacklist/stolen/duplicate checks → toll + 18 % GST + overspeed fine → FASTag → wallet → PENDING → notifications → WebSocket broadcast → audit log.

Response `200`:
```json
{
  "transaction": { "...": "Transaction object", "total_amount": 2176.70, "status": "SUCCESS", "payment_method": "FASTAG" },
  "violations": [ { "...": "Violation object", "type": "OVERSPEED", "fine_amount": 2100.0 } ],
  "plate_valid": true,
  "normalized_plate": "KA05MN4321",
  "message": "Toll ₹76.70 + fine ₹2100.00 deducted from FASTag"
}
```
Possible outcomes: deducted from FASTag / wallet; insufficient balance → PENDING; unregistered vehicle → PENDING (owner UNKNOWN); exempt vehicle → ₹0 SUCCESS; **invalid plate → `transaction: null`, `plate_valid: false`** (an "Unreadable number plate" notification is raised, no transaction is stored). Overspeed fine = ₹500 + ₹100 × ⌈speed − limit⌉, cap ₹5 000; severity LOW ≤ 10 km/h over, MEDIUM 11–20, HIGH > 20.
Errors: `401 Invalid API key`, `404 Unknown camera_code`, `422` schema.

```bash
curl -X POST http://localhost:8000/api/v1/detections/event \
  -H "X-API-Key: tollvision-ai-key" -H "Content-Type: application/json" \
  -d '{"camera_code":"CAM-01","vehicle_number_raw":"MH12AB1234","vehicle_class":"car","confidence":0.9,"plate_confidence":0.85,"speed_kmph":42.5,"timestamp":"2026-12-02T10:00:00"}'
```

### `POST /detections/simulate` — Any
`{ "count": 5, "camera_code": "CAM-01" }` (count 1–20, camera optional) → `[DetectionResult, ...]` — same pipeline, synthetic events. Used by the **Simulate** button.

### `POST /detections/upload` — Any (multipart)
Fields: `file` (image/jpeg|png), `camera_code`. Runs `ai_module` on the image (or simulation fallback) → DetectionResult.
```bash
curl -X POST http://localhost:8000/api/v1/detections/upload -H "Authorization: Bearer $TOKEN" \
  -F "file=@car.jpg" -F "camera_code=CAM-01"
```

### `GET /detections/live?limit=20` — Any
Recent detection events for the Live Camera feed:
```json
[{ "time": "2026-12-02T09:40:10", "camera_code": "CAM-03", "vehicle_number": "KA05MN4321", "vehicle_type_code": "CAR",
   "speed_kmph": 46.0, "status": "SUCCESS", "violation": "OVERSPEED", "confidence": 0.93 }]
```
(Exact field list follows backend implementation; see Swagger.)

---

## 11. Reports — `/reports`

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/reports` | Any | Paginated history |
| POST | `/reports/generate` | Any | Generate a report file |
| GET | `/reports/{id}/download` | Any | File download |

```json
// POST /reports/generate
{ "report_type": "REVENUE", "format": "PDF", "date_from": "2026-11-01", "date_to": "2026-11-30" }
// 201
{ "id": 14, "download_url": "/api/v1/reports/14/download" }
```
`report_type` ∈ DAILY, WEEKLY, MONTHLY, REVENUE, VIOLATION, VEHICLE; `format` ∈ PDF (reportlab), EXCEL (openpyxl `.xlsx`), CSV.
Errors: `400 date_from after date_to`.

---

## 12. Analytics — `/analytics` (Any)

**`GET /analytics/overview?days=30`**
```json
{
  "revenue_by_day": [{ "date": "2026-11-03", "revenue": 12450.2 }],
  "violations_by_type": [{ "type": "OVERSPEED", "count": 312 }, { "type": "DUPLICATE_PLATE", "count": 9 }],
  "speed_distribution": [{ "bucket": "0-10", "count": 14 }, { "bucket": "10-20", "count": 420 }],
  "top_vehicles": [{ "vehicle_number": "MH12AB1234", "passes": 41, "total_paid": 3144.7 }],
  "peak_hours": [{ "hour": 9, "vehicles": 1630 }]
}
```
**`GET /analytics/heatmap?days=7`** → 168 cells `[{ "day": "Mon", "hour": 0, "count": 3 }, ...]`

**`GET /analytics/predictions?days_ahead=7`**
```json
{
  "revenue": [{ "date": "2026-12-03", "predicted": 12890.5, "lower": 11020.1, "upper": 14760.9 }],
  "traffic": [{ "date": "2026-12-03", "predicted_vehicles": 166 }],
  "method": "linear-regression+weekday-seasonality"
}
```

---

## 13. Users — `/users` (Admin)

| Method | Path | Description |
|---|---|---|
| GET | `/users` | Paginated, filter `role` |
| POST | `/users` | `{full_name, email, username, password, role, phone}` → `201` User |
| PUT | `/users/{id}` | Update (password optional) |
| DELETE | `/users/{id}` | `400 Cannot delete yourself` |
| POST | `/users/{id}/toggle-active` | Flip `is_active` |
| GET | `/users/permissions` | Static matrix |

```json
// GET /users/permissions
{ "ADMIN": ["dashboard:view","vehicles:write","users:manage","settings:write","logs:view","violations:waive", "..."],
  "OPERATOR": ["dashboard:view","vehicles:read","transactions:settle","wallets:recharge","reports:generate", "..."] }
```

---

## 14. Notifications — `/notifications` (Any)

| Method | Path | Description |
|---|---|---|
| GET | `/notifications?unread_only=true` | Paginated (own + broadcast) |
| POST | `/notifications/{id}/read` | Mark one read |
| POST | `/notifications/read-all` | Mark all read |
| GET | `/notifications/unread-count` | `{ "count": 4 }` |

### WebSocket `ws://localhost:8000/api/v1/ws/notifications?token=<jwt>`
Server pushes JSON messages:
```json
{ "event": "transaction", "data": { "...": "Transaction object" } }
{ "event": "violation",   "data": { "...": "Violation object" } }
{ "event": "notification","data": { "...": "Notification object" } }
```
Invalid token → connection closed with code `1008` (policy violation).

```js
const ws = new WebSocket(`ws://localhost:8000/api/v1/ws/notifications?token=${token}`);
ws.onmessage = (e) => { const { event, data } = JSON.parse(e.data); console.log(event, data); };
```
Command line: `npx wscat -c "ws://localhost:8000/api/v1/ws/notifications?token=$TOKEN"`

---

## 15. Logs — `GET /logs` (Admin)
Paginated; filters `action`, `user_id`, `date_from`, `date_to`.
```json
{ "items": [{ "id": 9001, "user_id": 1, "username": "admin", "action": "SETTLE", "entity": "transaction",
  "entity_id": "5013", "details": "CASH", "ip_address": "127.0.0.1", "created_at": "2026-12-02T10:02:11" }],
  "total": 1, "page": 1, "page_size": 10, "pages": 1 }
```

## 16. Settings — `/settings`
- `GET /settings` (Any) → `{ "SPEED_LIMIT_KMPH": "30", "GST_PERCENT": "18", "PLAZA_NAME": "TollVision Smart Plaza - NH48", "OVERSPEED_BASE_FINE": "500", "OVERSPEED_PER_KMPH": "100" }`
- `PUT /settings` (Admin) → body `{ "SPEED_LIMIT_KMPH": "40" }` → updated map.

## 17. Static media
`GET /media/<path>` serves images saved under `backend/media/` (plates, vehicles, evidence).

---

## 18. Testing with Postman
1. Import `http://localhost:8000/openapi.json` (Postman → Import → Link). All endpoints are generated.
2. Create an environment with `baseUrl = http://localhost:8000/api/v1` and `token`.
3. In the login request's *Tests* tab: `pm.environment.set("token", pm.response.json().access_token);`
4. Set collection Authorization → Bearer Token → `{{token}}`.
