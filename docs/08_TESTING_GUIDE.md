# Testing Guide

## 1. Test Strategy

| Level | What | Tools | Who |
|---|---|---|---|
| **Unit** | Pure functions: plate normalisation/validation, fine calculation, toll + GST, speed formula, tracker, classifier heuristics, password hashing, JWT | `pytest` | Developers |
| **Integration** | API + DB together: login → token → protected routes, `/detections/event` full pipeline writes txn/violation/wallet rows, report generation, WebSocket | `pytest` + FastAPI `TestClient` (httpx) + SQLite temp DB | Developers |
| **System** | Whole stack: AI CLI (sim) → backend → MySQL → React UI, Docker compose | Manual + browser, Swagger, Postman | Testers |
| **Performance** | Throughput and latency of ingestion and list APIs | Locust | Testers |
| **CV accuracy** | Detection mAP, OCR accuracy, speed MAE | `yolo val`, `python -m ai_module.evaluate` | AI team |
| **UAT** | Operators perform real tasks against acceptance criteria | Checklist (§9) | Guide / end users |

Approach: black-box test cases derived from SRS functional requirements (traceability in SRS §8) plus white-box unit tests for business-critical branches (deduction order, fine cap, regex edge cases). Boundary-value analysis is applied to speed (= limit, limit + 0.1, fine cap) and amounts (balance = total, balance = total − 0.01).

---

## 2. Running Automated Tests

### Backend
```bash
cd backend
# activate venv first
pytest -q                      # all tests
pytest -q -k detection         # subset by keyword
pytest --maxfail=1 -x -v       # stop at first failure, verbose
pytest --cov=app --cov-report=term-missing    # coverage (pip install pytest-cov)
```
Tests use an isolated SQLite database (configured in `tests/conftest.py` via `DATABASE_URL`/dependency override) so they never touch the development or MySQL database.

### AI module
```bash
# from repository root
python -m pytest ai_module/tests -q
```
These run without PyTorch: they test the validator, speed estimator, tracker, classifier and simulator; YOLO/EasyOCR tests are skipped automatically when the libraries are not installed (`pytest.importorskip`).

### Frontend
```bash
cd frontend
npm run lint
npm run build      # build must succeed with no errors
```

### Example unit tests (illustrative)
```python
from ai_module.plate_validator import normalize_plate, is_valid_plate

def test_ocr_confusion_fixed():
    assert normalize_plate("KA O5 MN 432I") == "KA05MN4321"

def test_bh_series_valid():
    assert is_valid_plate("22BH1234AB")

def test_overspeed_fine_rounds_up_and_caps(rules):     # rules: TollRules with limit 30
    assert overspeed_fine(46.15, rules)[0] == 2200       # ceil(16.15)=17 -> 500 + 1700
    assert overspeed_fine(100, rules)[0] == 5000         # 7500 capped
```

---

## 3. Test Case Table

Fill **Actual** and **Status** during the test cycle (P = Pass, F = Fail). Preconditions unless stated: backend running with seed data, logged in as `operator`.

### 3.1 Authentication
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-01 | FR-1 | Login `admin` / `Admin@123` | 200, token returned, redirected to Dashboard | | |
| TC-02 | FR-1 | Login with e-mail instead of username | 200, same as TC-01 | | |
| TC-03 | FR-1, NFR-10 | Login with wrong password | 401 "Invalid credentials", no hint which field | | |
| TC-04 | FR-5 | 6 wrong logins within 1 min from same IP | 6th returns 429 | | |
| TC-05 | FR-7 | As operator call `POST /users` | 403 Forbidden | | |
| TC-06 | FR-3 | Call `/auth/me` with expired/tampered token | 401; UI redirects to login | | |

### 3.2 Toll processing
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-07 | FR-20, FR-22 | Post event: registered CAR, FASTag ₹500, speed 25 | SUCCESS, FASTAG, toll 65, tax 11.70, total 76.70, balance_after 423.30 | | |
| TC-08 | FR-22 | Event for vehicle with FASTag ₹10, wallet ₹500 (CAR) | SUCCESS, payment_method WALLET, wallet_transaction DEBIT created | | |
| TC-09 | FR-22 | Event for TRUCK with FASTag ₹40, wallet ₹100 | PENDING, notification "insufficient balance" | | |
| TC-10 | FR-22 (boundary) | FASTag balance exactly equals total | SUCCESS, balance_after 0.00 | | |
| TC-11 | FR-21 | Event with class `motorcycle` | SUCCESS ₹0, no deduction | | |
| TC-12 | FR-21 | Event with class `emergency` | SUCCESS ₹0 | | |
| TC-13 | FR-24 | Event with valid but unregistered plate `RJ14ZZ9999` | PENDING, owner UNKNOWN, notification | | |
| TC-14 | FR-18, FR-19 | Event with raw `mh-12 ab 1z34` | normalized_plate `MH12AB1234`, plate_valid true | | |
| TC-15 | FR-19 | Event with raw `HELLO123` | 200, `plate_valid: false`, `transaction: null`, "Unreadable number plate" notification | | |
| TC-16 | FR-25, FR-26 | Settle TC-09 txn with CASH; download receipt PDF | status SUCCESS, method CASH; PDF opens with QR code | | |

### 3.3 Violations
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-17 | FR-29 | CAR event speed 40.0, limit 30 | OVERSPEED, fine ₹1500, txn total 1576.70 | | |
| TC-18 | FR-29 (boundary) | Speed exactly 30.0 | No violation | | |
| TC-19 | FR-29 (cap) | Speed 100 | Fine capped at ₹5000 | | |
| TC-20 | FR-31 | Same plate on CAM-01 then CAM-02 within 5 s | DUPLICATE_PLATE violation | | |
| TC-21 | FR-32 | Event for a blacklisted seed vehicle | BLACKLISTED violation, HIGH severity notification pushed | | |
| TC-22 | FR-34 | Operator tries waive → 403; admin waives with reason | Operator 403; admin → WAIVED | | |

### 3.4 Vehicles & wallet
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-23 | FR-36 | Search "MH12", filter type CAR, page 2 | Correct filtered paginated list, `total` consistent | | |
| TC-24 | FR-37 | Admin adds vehicle with existing plate | 409 duplicate error, toast shown | | |
| TC-25 | FR-37 | Admin adds vehicle with plate `ABC` | 422 invalid plate | | |
| TC-26 | FR-38 | Admin marks vehicle stolen, then simulate its pass | STOLEN violation + alert | | |
| TC-27 | FR-40 | Recharge FASTag ₹500 via UPI | fastag_balance +500, history row RECHARGE | | |

### 3.5 Cameras & dashboard
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-28 | FR-41 | Admin adds camera with existing code `CAM-01` | 409 | | |
| TC-29 | FR-43 | Open Live Camera page for CAM-01 | MJPEG stream / snapshot visible, feed updates | | |
| TC-30 | FR-44, FR-45 | Note dashboard stats, click *Simulate* (5 events) | Today counts increase by 5, charts & recent txns refresh without reload | | |

### 3.6 AI module
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-31 | FR-16 | Run `python -m ai_module.run --source sim --max-events 5` | 5 events posted, backend logs 5 results | | |
| TC-32 | FR-16 | Run on Python without torch, `--source video.mp4` | Warning, falls back to simulation, no crash | | |
| TC-33 | FR-14 | Unit: d = 10 m, t₁ = 0, t₂ = 0.9 s | 40.0 km/h | | |
| TC-34 | FR-13 | Unit: two boxes moving 10 px/frame for 20 frames | Same 2 track IDs throughout | | |
| TC-35 | FR-18 | `normalize_plate("22 BH 1234 AB")` | `22BH1234AB` valid | | |
| TC-36 | FR-11 | Classifier: car box area 6 % of frame | `suv` | | |
| TC-37 | FR-15 | Wrong API key | 401, AI client logs error and queues/retries | | |
| TC-38 | FR-28 | Upload a car JPEG on Live Camera page | Detection result returned (real or simulated), txn created | | |

### 3.7 Reports, analytics, notifications, admin
| TC | Requirement | Steps | Expected result | Actual | Status |
|---|---|---|---|---|---|
| TC-39 | FR-48 | Generate REVENUE / PDF / last 30 days; then EXCEL; then CSV | Files download, open correctly, totals match dashboard | | |
| TC-40 | FR-46, FR-47 | Open Analytics page | Heat-map 7×24, predictions for next 7 days with bounds | | |
| TC-41 | FR-50 | Keep Dashboard open, post overspeed event from Swagger | Toast/bell updates within 1 s | | |
| TC-42 | FR-51 | Mark all notifications read | unread-count = 0, badge cleared | | |
| TC-43 | FR-53 | Admin tries to delete own account | 400 "Cannot delete yourself" | | |
| TC-44 | FR-53 | Deactivate operator, then log in as that operator | Login refused | | |
| TC-45 | FR-56 | Change speed limit to 40, post event at 38 km/h | No violation | | |
| TC-46 | FR-55 | Perform settle; open Logs page as admin | SETTLE entry with user, IP, time | | |

---

## 4. API Testing via Swagger UI
1. Open http://localhost:8000/docs.
2. `POST /api/v1/auth/login` → *Try it out* → copy `access_token`.
3. Click **Authorize** (top right) → paste token (Bearer) → all locked endpoints are now callable.
4. For `POST /detections/event`, either keep admin JWT or enter `X-API-Key` header value.
5. Inspect response bodies and status codes against [04_API_DOCUMENTATION.md](04_API_DOCUMENTATION.md).

## 5. API Testing via Postman / curl
- Import `http://localhost:8000/openapi.json` → collection auto-generated.
- Login test script stores the token: `pm.environment.set("token", pm.response.json().access_token)`.
- Add tests, e.g.
  ```js
  pm.test("status 200", () => pm.response.to.have.status(200));
  pm.test("total = toll + tax + fine", () => {
    const t = pm.response.json().transaction;
    pm.expect(+(t.toll_amount + t.tax_amount + t.fine_amount).toFixed(2)).to.eql(t.total_amount);
  });
  ```
- Run the collection with **Collection Runner** or CLI `newman run tollvision.postman_collection.json -e local.json`.

## 6. WebSocket test
```bash
npx wscat -c "ws://localhost:8000/api/v1/ws/notifications?token=<JWT>"
# in another terminal post an event; a {"event":"transaction",...} message must appear
```

## 7. System Test Scenario (end-to-end demo script)
1. Start backend, frontend, AI simulation (`--interval 2`).
2. Dashboard: counters rise, *Recent transactions* fills, alerts appear for overspeed.
3. Open Violations → find newest OVERSPEED → *Pay* via UPI → status PAID.
4. Transactions → filter PENDING → *Settle* CASH → receipt PDF with QR.
5. Vehicles → blacklist a vehicle → Swagger: post its plate → HIGH alert appears.
6. Reports → generate VIOLATION Excel → open file.
7. Logs (admin) → every action above is listed.

## 8. Performance Testing (Locust)
`locustfile.py` (place in `backend/tests/perf/`, run separately):
```python
from locust import HttpUser, task, between
import random, datetime

PLATES = ["MH12AB1234", "KA05MN4321", "DL3CAF0001", "GJ01KL4455"]

class AINode(HttpUser):
    wait_time = between(0.1, 0.5)
    headers = {"X-API-Key": "tollvision-ai-key"}

    @task
    def detection(self):
        self.client.post("/api/v1/detections/event", headers=self.headers, json={
            "camera_code": "CAM-01", "vehicle_number_raw": random.choice(PLATES),
            "vehicle_class": "car", "confidence": 0.9, "plate_confidence": 0.85,
            "speed_kmph": random.uniform(10, 50),
            "timestamp": datetime.datetime.now().isoformat()})

class Operator(HttpUser):
    wait_time = between(1, 3)
    def on_start(self):
        r = self.client.post("/api/v1/auth/login", json={"username": "operator", "password": "Operator@123"})
        self.client.headers["Authorization"] = "Bearer " + r.json()["access_token"]
    @task(3)
    def dashboard(self): self.client.get("/api/v1/dashboard/stats")
    @task(1)
    def txns(self): self.client.get("/api/v1/transactions?page=1&page_size=20")
```
```bash
pip install locust
locust -f backend/tests/perf/locustfile.py --host http://localhost:8000
# open http://localhost:8089 ; e.g. 50 users, spawn rate 5
```
Record: requests/s, median & p95 latency, failure %. Acceptance: p95 `/detections/event` < 300 ms (MySQL, 4 cores) — NFR-1. Note: login is rate-limited, so the Operator user logs in once per simulated user. SQLite serialises writes, so run performance tests against MySQL.

| Endpoint | Users | RPS | p50 (ms) | p95 (ms) | Errors |
|---|---|---|---|---|---|
| POST /detections/event | | | | | |
| GET /dashboard/stats | | | | | |
| GET /transactions | | | | | |

## 9. CV Accuracy Testing
See [05_AI_MODULE.md §8](05_AI_MODULE.md#8-evaluation-methodology).
1. Dataset: ≥ 300 frames (day/night/rain), YOLO-format labels; ≥ 200 plate crops with `labels.csv`.
2. Detection: `yolo val model=yolov8n.pt data=toll.yaml imgsz=640` → precision, recall, mAP@0.5, mAP@0.5:0.95.
3. OCR: `python -m ai_module.evaluate --images data/plates --labels data/plates/labels.csv` → exact-match and character accuracy, raw vs corrected.
4. Speed: drive at known speeds (GPS) 20/30/40/50 km/h × 5 runs → MAE and MAPE.

## 10. User Acceptance Testing (UAT) Checklist
| # | Acceptance criterion | Accepted (Y/N) | Remarks |
|---|---|---|---|
| 1 | Operator can find any vehicle by plate in < 10 s | | |
| 2 | Pending transaction can be settled and receipt printed | | |
| 3 | Overspeed alerts appear without refreshing the page | | |
| 4 | Admin can change tariff and speed limit, effective immediately | | |
| 5 | Reports open in Excel/PDF reader with correct totals | | |
| 6 | UI usable on a tablet | | |
| 7 | Unauthorised pages hidden from operator | | |

## 11. Defect Log Template
| Bug ID | TC | Description | Severity | Status | Fixed in |
|---|---|---|---|---|---|
| BUG-01 | | | | | |
