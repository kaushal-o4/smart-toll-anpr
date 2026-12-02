# System Design Document

**Project:** TollVision — AI-Based Smart Barrier-Free Toll Collection and Speed Enforcement System Using ANPR

This document presents the architecture and the UML/structured-analysis diagrams of the system. All diagrams are written in Mermaid and render directly on GitHub.

---

## Contents
1. [Architectural Style](#1-architectural-style)
2. [System Architecture Diagram](#2-system-architecture-diagram)
3. [Data Flow Diagrams (Level 0, 1, 2)](#3-data-flow-diagrams)
4. [ER Diagram](#4-entity-relationship-diagram)
5. [Use Case Diagram](#5-use-case-diagram)
6. [Class Diagram](#6-class-diagram)
7. [Sequence Diagrams](#7-sequence-diagrams)
8. [Activity Diagram](#8-activity-diagram)
9. [State Diagrams](#9-state-diagrams)
10. [Component Diagram](#10-component-diagram)
11. [Deployment Diagram](#11-deployment-diagram)
12. [Key Design Decisions](#12-key-design-decisions)

---

## 1. Architectural Style

TollVision follows a **three-tier, layered, event-driven** architecture.

| Tier | Technology | Layers inside the tier |
|---|---|---|
| Edge / Perception | `ai_module` (Python, OpenCV, YOLOv8, EasyOCR) | Capture → Detect → Track → Plate OCR → Speed → Publish |
| Application | FastAPI (`backend/app`) | **Routes** (`api/v1/routes`) → **Services** (`services`) → **Repositories** (`repositories`) → **Models** (`models`, SQLAlchemy) ; cross-cutting: `core` (config, security), `utils`, `schemas` (Pydantic) |
| Presentation | React + Vite SPA (`frontend/src`) | Pages → Components → Hooks (react-query) → API client (Axios) |
| Data | MySQL 8 (prod) / SQLite (dev) | 12 normalised tables |

**Why layered?** Routes only handle HTTP concerns (validation, auth, status codes); services hold business rules (tariff, fines, deduction order); repositories isolate the ORM queries. This makes the toll pipeline unit-testable without HTTP and lets the DB be swapped (SQLite ↔ MySQL) with zero service changes.

**Why event-driven?** The AI node does not know business rules. It emits a *detection event*; the backend decides tolls/fines and *broadcasts* the result over WebSocket. Cameras can be added without touching the backend.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
  subgraph EDGE["Edge Layer (Toll Gantry)"]
    C1[CAM-01 Entry Lane 1]
    C2[CAM-02 Entry Lane 2]
    C3[CAM-03 Speed Zone A]
    C4[CAM-04 Exit Lane]
    subgraph AIM["ai_module"]
      CAP[Frame Capture<br/>OpenCV / Simulator]
      DET[Vehicle Detector<br/>YOLOv8]
      TRK[Centroid Tracker]
      PLT[Plate Localiser + EasyOCR]
      SPD[Speed Estimator<br/>2 virtual lines]
      PUB[Event Publisher<br/>HTTP client]
    end
    C1 & C2 & C3 & C4 --> CAP --> DET --> TRK --> PLT --> SPD --> PUB
  end

  subgraph APP["Application Layer — FastAPI :8000"]
    API[REST Routes /api/v1]
    WS[WebSocket Hub]
    SVC[Services<br/>Toll · Fine · Wallet · Report · Analytics · Notification]
    REPO[Repositories]
    SEC[Security<br/>JWT · bcrypt · RBAC · Rate limit]
    MEDIA[/media static files/]
  end

  subgraph DATA["Data Layer"]
    DB[(MySQL 8 / SQLite)]
    FS[(Evidence images<br/>backend/media)]
  end

  subgraph UI["Presentation Layer — React :5173"]
    SPA[Dashboard SPA<br/>React Query + Recharts]
  end

  PUB -- "POST /detections/event<br/>X-API-Key" --> API
  API --> SEC --> SVC --> REPO --> DB
  SVC --> FS
  SVC -- publish --> WS
  SPA -- "HTTPS JSON (JWT)" --> API
  WS -- "wss push" --> SPA
  MEDIA --> SPA
```

---

## 3. Data Flow Diagrams

### 3.1 DFD Level 0 (Context Diagram)

```mermaid
flowchart LR
  CAM[/Camera / Video Source/]
  ADM[/Administrator/]
  OPR[/Operator/]
  OWN[/Vehicle Owner/]
  P0((0<br/>TollVision<br/>System))
  CAM -- video frames --> P0
  ADM -- master data, settings, user mgmt --> P0
  P0 -- dashboards, reports, logs --> ADM
  OPR -- settlements, recharges, manual fines --> P0
  P0 -- live feed, alerts, receipts --> OPR
  P0 -- SMS / e-mail receipt (mock) --> OWN
```

### 3.2 DFD Level 1

```mermaid
flowchart TB
  CAM[/Camera/]
  USR[/Admin / Operator/]
  P1((1.0<br/>Detect &<br/>Recognise))
  P2((2.0<br/>Process<br/>Toll))
  P3((3.0<br/>Enforce<br/>Violations))
  P4((4.0<br/>Manage<br/>Master Data))
  P5((5.0<br/>Notify))
  P6((6.0<br/>Report &<br/>Analyse))
  P7((7.0<br/>Authenticate))
  D1[(D1 vehicles / vehicle_types)]
  D2[(D2 transactions)]
  D3[(D3 violations)]
  D4[(D4 wallets / wallet_transactions)]
  D5[(D5 notifications)]
  D6[(D6 users / logs / settings)]
  D7[(D7 reports)]

  CAM -- frames --> P1
  P1 -- detection event --> P2
  P2 -- lookup vehicle --> D1
  P2 -- debit --> D4
  P2 -- transaction --> D2
  P2 -- speed, plate, class --> P3
  P3 -- read settings --> D6
  P3 -- violation --> D3
  P2 & P3 -- event --> P5
  P5 --> D5
  P5 -- push --> USR
  USR -- credentials --> P7
  P7 -- verify --> D6
  USR -- CRUD --> P4
  P4 --> D1
  P4 --> D6
  USR -- report request --> P6
  P6 -- read --> D2 & D3
  P6 -- file --> D7
  P6 -- charts / files --> USR
```

### 3.3 DFD Level 2 — Process 2.0 "Process Toll"

```mermaid
flowchart TB
  IN[/Detection event/] --> P21((2.1<br/>Normalise &<br/>validate plate))
  P21 -- invalid --> P28((2.8<br/>Notify 'unreadable plate'<br/>no transaction))
  P21 -- valid plate --> P22((2.2<br/>Lookup<br/>vehicle))
  D1[(vehicles)] --> P22
  P22 -- not found --> P27
  P22 -- found --> P23((2.3<br/>Security checks<br/>blacklist/stolen/dup))
  P23 -- flags --> P3[[3.0 Enforce Violations]]
  P23 --> P24((2.4<br/>Compute toll<br/>+ GST + fine))
  D0[(vehicle_types / settings)] --> P24
  P24 --> P25((2.5<br/>Deduct<br/>FASTag→Wallet))
  D4[(wallets)] <--> P25
  P25 -- insufficient --> P27
  P25 -- paid --> P26((2.6<br/>Create SUCCESS txn<br/>+ QR))
  P26 --> D2[(transactions)]
  P27 --> D2
  P28 --> P5
  P26 & P27 --> P5[[5.0 Notify / WebSocket]]
```

### 3.4 DFD Level 2 — Process 1.0 "Detect & Recognise" (AI module)

```mermaid
flowchart LR
  F[/Frame/] --> A((1.1 Resize &<br/>ROI crop)) --> B((1.2 YOLOv8<br/>detect)) --> C((1.3 Class<br/>mapping)) --> D((1.4 Centroid<br/>track)) --> E((1.5 Line<br/>crossing → Δt → speed))
  D --> G((1.6 Plate<br/>localise)) --> H((1.7 Preprocess<br/>+ EasyOCR)) --> I((1.8 Plate vote<br/>across frames))
  E & I --> J((1.9 Build event<br/>& POST))
```

---

## 4. Entity-Relationship Diagram

```mermaid
erDiagram
  USERS {
    int id PK
    string full_name
    string email UK
    string username UK
    string hashed_password
    string role "ADMIN|OPERATOR"
    bool is_active
    string phone
    datetime last_login
    datetime created_at
    datetime updated_at
  }
  VEHICLE_TYPES {
    int id PK
    string code UK "CAR|SUV|TRUCK|BUS|BIKE|AUTO_RICKSHAW|EMERGENCY"
    string name
    decimal toll_amount
    bool is_exempt
  }
  VEHICLES {
    int id PK
    string vehicle_number UK
    string owner_name
    string owner_phone
    string owner_email
    int vehicle_type_id FK
    string model
    string manufacturer
    string color
    string rc_number UK
    string fastag_id UK
    decimal fastag_balance
    string insurance_number
    date insurance_expiry
    date registration_date
    bool is_blacklisted
    bool is_stolen
    datetime created_at
    datetime updated_at
  }
  WALLETS {
    int id PK
    int vehicle_id FK,UK
    decimal balance
    datetime updated_at
  }
  WALLET_TRANSACTIONS {
    int id PK
    int wallet_id FK
    string type "RECHARGE|DEBIT|REFUND"
    decimal amount
    decimal balance_after
    string reference
    datetime created_at
  }
  CAMERAS {
    int id PK
    string code UK
    string name
    string location
    string lane
    string status "ONLINE|OFFLINE|MAINTENANCE"
    int fps
    string resolution
    string stream_url
    datetime last_heartbeat
    datetime created_at
  }
  TRANSACTIONS {
    int id PK
    string txn_id UK
    int vehicle_id FK "nullable"
    string vehicle_number
    string owner_name
    string vehicle_type_code
    int camera_id FK
    decimal toll_amount
    decimal tax_amount
    decimal fine_amount
    decimal total_amount
    string payment_method
    string status "SUCCESS|PENDING|FAILED"
    decimal balance_after
    float speed_kmph
    string plate_image_path
    string vehicle_image_path
    float confidence
    string qr_code
    datetime created_at
  }
  VIOLATIONS {
    int id PK
    string violation_id UK
    int vehicle_id FK "nullable"
    string vehicle_number
    string type
    string description
    float speed_kmph
    float speed_limit
    decimal fine_amount
    string status "UNPAID|PAID|WAIVED"
    string severity "LOW|MEDIUM|HIGH"
    string evidence_image_path
    int camera_id FK
    int transaction_id FK "nullable"
    datetime created_at
    datetime paid_at
  }
  NOTIFICATIONS {
    int id PK
    string title
    string message
    string type "INFO|WARNING|ALERT|SUCCESS"
    string severity
    bool is_read
    int user_id FK "null = broadcast"
    string link
    datetime created_at
  }
  LOGS {
    int id PK
    int user_id FK "nullable"
    string action
    string entity
    string entity_id
    string details
    string ip_address
    datetime created_at
  }
  REPORTS {
    int id PK
    string name
    string report_type
    string format "PDF|EXCEL|CSV"
    date date_from
    date date_to
    string file_path
    int generated_by FK
    datetime created_at
  }
  SETTINGS {
    int id PK
    string key UK
    string value
  }

  VEHICLE_TYPES ||--o{ VEHICLES : classifies
  VEHICLES ||--|| WALLETS : owns
  WALLETS ||--o{ WALLET_TRANSACTIONS : records
  VEHICLES |o--o{ TRANSACTIONS : "charged in"
  CAMERAS ||--o{ TRANSACTIONS : captures
  VEHICLES |o--o{ VIOLATIONS : commits
  CAMERAS ||--o{ VIOLATIONS : evidences
  TRANSACTIONS |o--o{ VIOLATIONS : "fine attached to"
  USERS |o--o{ NOTIFICATIONS : receives
  USERS |o--o{ LOGS : performs
  USERS ||--o{ REPORTS : generates
```

`transactions.vehicle_id` and `violations.vehicle_id` are nullable so that passes of **unregistered** plates can still be recorded (the raw `vehicle_number` is denormalised into the row for that reason). Full column-level detail is in [03_DATABASE.md](03_DATABASE.md).

---

## 5. Use Case Diagram

Mermaid has no native UML use-case diagram, so it is drawn as a flowchart (actors = stadium nodes, use cases = rounded nodes, system boundary = subgraph).

```mermaid
flowchart LR
  ADMIN([👤 Admin])
  OPER([👤 Operator])
  AIN([⚙ AI Module])
  OWNER([👤 Vehicle Owner])

  subgraph SYS["TollVision System"]
    UC1(Login / Logout / Reset password)
    UC2(View dashboard & live camera)
    UC3(Search vehicles)
    UC4(Manage vehicles & tariffs)
    UC5(Blacklist / mark stolen)
    UC6(View & settle transactions)
    UC7(Print / e-mail receipt)
    UC8(View / pay violations)
    UC9(Waive violation)
    UC10(Recharge wallet / FASTag)
    UC11(Generate & download reports)
    UC12(View analytics & predictions)
    UC13(Manage cameras)
    UC14(Manage users)
    UC15(Edit settings)
    UC16(View audit logs)
    UC17(Simulate / upload detection)
    UC18(Submit detection event)
    UC19(Send heartbeat)
    UC20(Receive notifications)
    UC21(Receive SMS / receipt)
  end

  OPER --- UC1 & UC2 & UC3 & UC6 & UC7 & UC8 & UC10 & UC11 & UC12 & UC17 & UC20
  ADMIN --- UC1 & UC2 & UC4 & UC5 & UC9 & UC13 & UC14 & UC15 & UC16
  ADMIN -. inherits all operator use cases .-> OPER
  AIN --- UC18 & UC19
  OWNER --- UC21
  UC18 -. include .-> UC20
```

---

## 6. Class Diagram

### 6.1 Domain model (SQLAlchemy ORM classes)

```mermaid
classDiagram
  class User {
    +int id
    +str full_name
    +str email
    +str username
    +str hashed_password
    +Role role
    +bool is_active
    +str phone
    +datetime last_login
  }
  class VehicleType {
    +int id
    +str code
    +str name
    +Decimal toll_amount
    +bool is_exempt
  }
  class Vehicle {
    +int id
    +str vehicle_number
    +str owner_name
    +str fastag_id
    +Decimal fastag_balance
    +bool is_blacklisted
    +bool is_stolen
    +VehicleType vehicle_type
    +Wallet wallet
  }
  class Wallet {
    +int id
    +Decimal balance
    +List~WalletTransaction~ history
  }
  class WalletTransaction {
    +WalletTxnType type
    +Decimal amount
    +Decimal balance_after
    +str reference
  }
  class Camera {
    +str code
    +str name
    +str lane
    +CameraStatus status
    +int fps
    +datetime last_heartbeat
  }
  class Transaction {
    +str txn_id
    +str vehicle_number
    +Decimal toll_amount
    +Decimal tax_amount
    +Decimal fine_amount
    +Decimal total_amount
    +PaymentMethod payment_method
    +TransactionStatus status
    +float speed_kmph
    +str qr_code
  }
  class Violation {
    +str violation_id
    +ViolationType type
    +float speed_kmph
    +Decimal fine_amount
    +FineStatus status
    +Severity severity
    +datetime paid_at
  }
  class Notification {
    +str title
    +str message
    +str type
    +Severity severity
    +bool is_read
  }
  class AuditLog {
    +str action
    +str entity
    +str entity_id
    +str ip_address
  }
  class Report {
    +str report_type
    +str format
    +date date_from
    +date date_to
    +str file_path
  }
  class Setting {
    +str key
    +str value
  }

  VehicleType "1" --> "*" Vehicle
  Vehicle "1" --> "1" Wallet
  Wallet "1" --> "*" WalletTransaction
  Vehicle "0..1" --> "*" Transaction
  Camera "1" --> "*" Transaction
  Vehicle "0..1" --> "*" Violation
  Transaction "0..1" --> "*" Violation
  Camera "1" --> "*" Violation
  User "1" --> "*" Report
  User "0..1" --> "*" Notification
  User "0..1" --> "*" AuditLog
```

### 6.2 Service layer and AI module classes

```mermaid
classDiagram
  class TollService {
    +process_detection(event) DetectionResult
    -compute_toll(vehicle_type) Decimal
    -compute_tax(toll) Decimal
    -deduct(vehicle, amount) PaymentOutcome
    -generate_txn_id() str
  }
  class FineService {
    +overspeed_fine(speed, limit) Decimal
    +check_duplicate(plate, camera, ts) bool
    +create_violation(...) Violation
    +pay(violation, method)
    +waive(violation, reason)
  }
  class PlateService {
    +normalize(raw) str
    +fix_confusions(text) str
    +is_valid(plate) bool
  }
  class WalletService {
    +recharge(vehicle, amount, target, method)
    +debit(wallet, amount, ref)
  }
  class NotificationService {
    +create(title, msg, type, severity, user_id)
    +broadcast(event, data)
  }
  class WebSocketManager {
    -connections: set
    +connect(ws, user)
    +disconnect(ws)
    +broadcast(message)
  }
  class ReportService {
    +generate(type, format, from, to, user) Report
    -to_pdf()
    -to_excel()
    -to_csv()
  }
  class AnalyticsService {
    +overview(days)
    +heatmap(days)
    +predictions(days_ahead)
  }
  class SmsService {
    +send(phone, text)
  }
  class AuthService {
    +authenticate(username, password) User
    +create_tokens(user, remember_me)
    +refresh(token)
  }

  class VehicleDetector {
    +detect(frame) List~Detection~
    -map_class(coco_id, box) str
  }
  class PlateRecognizer {
    +localize(vehicle_crop) ndarray
    +preprocess(img) ndarray
    +read(img) tuple
  }
  class CentroidTracker {
    +update(boxes) dict
    -max_disappeared: int
  }
  class SpeedEstimator {
    +line1_y: int
    +line2_y: int
    +distance_m: float
    +update(track_id, cy, t) float
  }
  class Simulator {
    +next_event() dict
    +render_frame() ndarray
  }
  class EventPublisher {
    +post(event)
    +heartbeat()
  }
  class Pipeline {
    +run(source)
  }

  TollService --> PlateService
  TollService --> FineService
  TollService --> WalletService
  TollService --> NotificationService
  NotificationService --> WebSocketManager
  NotificationService --> SmsService
  Pipeline --> VehicleDetector
  Pipeline --> CentroidTracker
  Pipeline --> PlateRecognizer
  Pipeline --> SpeedEstimator
  Pipeline --> EventPublisher
  Pipeline ..> Simulator : fallback
```

> Class/method names in the service layer are logical names; actual function names are listed in [13_CODE_WALKTHROUGH.md](13_CODE_WALKTHROUGH.md).

---

## 7. Sequence Diagrams

### 7.1 Vehicle passes toll → ANPR → automatic deduction (happy path)

```mermaid
sequenceDiagram
  autonumber
  participant Cam as Camera
  participant AI as ai_module
  participant API as FastAPI /detections/event
  participant TS as TollService
  participant DB as Database
  participant WS as WebSocket Hub
  participant UI as React Dashboard

  Cam->>AI: video frames (30 fps)
  AI->>AI: YOLOv8 detect + track
  AI->>AI: cross line1 (t1), line2 (t2) → speed
  AI->>AI: crop plate → EasyOCR → "MH12AB1234"
  AI->>API: POST event {camera_code, plate, class, speed, ts} + X-API-Key
  API->>API: verify API key, validate schema
  API->>TS: process_detection(event)
  TS->>TS: normalise + regex validate plate
  TS->>DB: SELECT vehicle by vehicle_number
  DB-->>TS: Vehicle (CAR, FASTag ₹500)
  TS->>TS: toll 65 + GST 11.70 = 76.70 (speed 28 ≤ 30, no fine)
  TS->>DB: BEGIN, UPDATE fastag_balance, INSERT transaction SUCCESS, INSERT log, COMMIT
  TS->>WS: broadcast {event:"transaction", data}
  WS-->>UI: push → toast + table refresh
  TS-->>API: DetectionResult
  API-->>AI: 200 {transaction, violations:[], plate_valid:true}
```

### 7.2 Overspeed fine

```mermaid
sequenceDiagram
  autonumber
  participant AI as ai_module
  participant API as /detections/event
  participant TS as TollService
  participant FS as FineService
  participant DB as Database
  participant NS as NotificationService
  participant SMS as SmsService (mock)

  AI->>API: event {plate:"KA05MN4321", speed_kmph: 46.0}
  API->>TS: process_detection
  TS->>DB: get setting SPEED_LIMIT_KMPH (=30)
  TS->>FS: overspeed_fine(46, 30)
  FS-->>TS: 500 + 100×16 = ₹2100 (cap 5000)
  TS->>DB: INSERT transaction (toll 65 + tax 11.70 + fine 2100 = 2176.70)
  TS->>DB: INSERT violation OVERSPEED, MEDIUM, UNPAID (linked to txn)
  TS->>NS: create("Overspeed detected", WARNING)
  NS->>DB: INSERT notification
  NS-->>NS: WebSocket broadcast {event:"violation"}
  NS->>SMS: send(owner_phone, "Fine ₹2100 ...")
  SMS->>DB: INSERT log (SMS_SENT)
  API-->>AI: 200 {transaction, violations:[OVERSPEED]}
```

### 7.3 Insufficient balance → PENDING → manual settlement

```mermaid
sequenceDiagram
  autonumber
  participant AI as ai_module
  participant TS as TollService
  participant DB as Database
  participant NS as NotificationService
  actor OP as Operator
  participant API as /transactions/{id}/settle

  AI->>TS: event {plate:"DL3CAF0001", class:"truck"}
  TS->>DB: vehicle → FASTag ₹40, wallet ₹100
  TS->>TS: total = 330 + 59.40 = 389.40
  alt FASTag ≥ total
    TS->>DB: debit FASTag
  else Wallet ≥ total
    TS->>DB: debit wallet + wallet_transaction DEBIT
  else both insufficient
    TS->>DB: INSERT transaction status=PENDING, payment_method=PENDING
    TS->>NS: "Insufficient balance" WARNING
  end
  OP->>API: POST settle {payment_method:"CASH"}
  API->>DB: UPDATE status=SUCCESS, method=CASH, INSERT log
  API-->>OP: 200 Transaction
```

### 7.4 Login with JWT

```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant FE as React Login Page
  participant API as POST /auth/login
  participant RL as Rate Limiter
  participant AS as AuthService
  participant DB as Database

  U->>FE: username / password / remember me
  FE->>API: JSON credentials
  API->>RL: check 5/min/IP
  alt limit exceeded
    RL-->>FE: 429 Too Many Requests
  end
  API->>AS: authenticate()
  AS->>DB: SELECT user WHERE username=? OR email=?
  AS->>AS: bcrypt.verify(password, hash)
  alt invalid or inactive
    AS-->>FE: 401 {"detail":"Invalid credentials"}
  else valid
    AS->>AS: sign JWT (sub, role, exp 8h / 7d) + refresh token
    AS->>DB: UPDATE last_login, INSERT log LOGIN
    AS-->>FE: {access_token, refresh_token, user}
    FE->>FE: store token, Axios interceptor adds Authorization header
    FE->>API: open WS /ws/notifications?token=...
  end
```

### 7.5 Report generation

```mermaid
sequenceDiagram
  autonumber
  actor OP as Operator
  participant FE as Reports Page
  participant API as POST /reports/generate
  participant RS as ReportService
  participant DB as Database
  participant FS as File Storage

  OP->>FE: choose REVENUE, PDF, 01-11-2026 → 30-11-2026
  FE->>API: {report_type, format, date_from, date_to}
  API->>RS: generate()
  RS->>DB: aggregate transactions/violations in range (ORM queries)
  RS->>RS: build table + summary (reportlab / openpyxl / csv)
  RS->>FS: write reports/REVENUE_20261101_20261130.pdf
  RS->>DB: INSERT reports row
  API-->>FE: {id, download_url}
  FE->>API: GET /reports/{id}/download
  API-->>FE: file stream (Content-Disposition: attachment)
```

---

## 8. Activity Diagram — Toll pipeline for one detection

```mermaid
flowchart TD
  S([Start: event received]) --> A{API key / JWT valid?}
  A -- No --> X1[401 Unauthorized] --> E([End])
  A -- Yes --> B[Normalise plate & fix OCR confusions]
  B --> C{Matches Indian / BH regex?}
  C -- No --> P1[No transaction<br/>Notify 'Unreadable plate' for manual review] --> E
  C -- Yes --> D{Vehicle registered?}
  D -- No --> P2[Create PENDING txn, owner UNKNOWN<br/>Notify 'Unregistered vehicle'] --> E
  D -- Yes --> F{Blacklisted or stolen?}
  F -- Yes --> V1[Violation BLACKLISTED/STOLEN<br/>HIGH severity alert]
  F -- No --> G
  V1 --> G{"Seen on other lane within 10 s<br/>or class mismatch?"}
  G -- Yes --> V2[Violation DUPLICATE_PLATE]
  G -- No --> H
  V2 --> H{speed > limit?}
  H -- Yes --> V3["fine = min(500 + 100·ceil(Δ), 5000)<br/>Violation OVERSPEED"]
  H -- No --> I
  V3 --> I["toll = tariff, tax = 18% of toll<br/>total = toll + tax + fine"]
  I --> J{Exempt or total = 0?}
  J -- Yes --> K[SUCCESS ₹0]
  J -- No --> L{FASTag ≥ total?}
  L -- Yes --> M[Debit FASTag → SUCCESS]
  L -- No --> N{Wallet ≥ total?}
  N -- Yes --> O[Debit wallet → SUCCESS]
  N -- No --> Q[PENDING + notify]
  K & M & O & Q --> R[Commit · audit log · WebSocket broadcast]
  R --> E
```

---

## 9. State Diagrams

### 9.1 Transaction lifecycle

```mermaid
stateDiagram-v2
  [*] --> Evaluating : detection event
  Evaluating --> SUCCESS : FASTag / wallet debited or exempt
  Evaluating --> PENDING : insufficient balance / unregistered vehicle
  Evaluating --> FAILED : processing error
  PENDING --> SUCCESS : operator settles (CASH / UPI)
  FAILED --> [*]
  SUCCESS --> [*] : receipt issued
```

### 9.2 Violation lifecycle

```mermaid
stateDiagram-v2
  [*] --> UNPAID : created (auto or manual)
  UNPAID --> PAID : pay(payment_method) / paid_at set
  UNPAID --> WAIVED : admin waive(reason)
  PAID --> [*]
  WAIVED --> [*]
```

### 9.3 Camera status

```mermaid
stateDiagram-v2
  [*] --> OFFLINE
  OFFLINE --> ONLINE : heartbeat received
  ONLINE --> OFFLINE : heartbeat timeout / admin
  ONLINE --> MAINTENANCE : admin
  MAINTENANCE --> ONLINE : admin
```

---

## 10. Component Diagram

```mermaid
flowchart LR
  subgraph FE["frontend (React)"]
    Pages --> Hooks[react-query hooks]
    Hooks --> Axios[api client + JWT interceptor]
    Pages --> UIKit[ui components<br/>shadcn-style]
    Pages --> Charts[Recharts]
    WSClient[WebSocket client] --> Pages
  end
  subgraph BE["backend (FastAPI)"]
    Routes[api/v1/routes/*] --> Deps[deps: auth, db session, RBAC]
    Routes --> Services[services/*]
    Services --> Repos[repositories/*]
    Repos --> Models[models/* ORM]
    Models --> Session[db/session]
    Core[core: config, security] --> Deps
    Services --> WSMgr[ws manager]
    Services --> Utils[utils: plate, qr, pdf]
  end
  subgraph AI["ai_module"]
    Run[run.py CLI] --> Pipe[pipeline]
    Pipe --> Det[detector]
    Pipe --> Ocr[plate / ocr]
    Pipe --> Trk[tracker]
    Pipe --> Spd[speed]
    Pipe --> Sim[simulator]
    Pipe --> Cli[api client]
  end
  Axios -- REST --> Routes
  WSClient -- WS --> WSMgr
  Cli -- REST --> Routes
  Session --> DB[(MySQL / SQLite)]
```

---

## 11. Deployment Diagram

```mermaid
flowchart TB
  subgraph Gantry["«device» Toll Gantry"]
    IPC1[«device» IP Camera ×4<br/>1080p, IR]
    EDGE[«device» Edge PC / Jetson<br/>ai_module, Python 3.11, CUDA]
    IPC1 -- RTSP --> EDGE
  end
  subgraph Server["«node» Application Server (Docker host / Render)"]
    NGINX[«container» nginx<br/>TLS, static SPA, reverse proxy]
    APIC[«container» backend<br/>uvicorn FastAPI :8000]
    VOL[(«volume» media, reports)]
    NGINX --> APIC
    APIC --> VOL
  end
  subgraph DBN["«node» Database Server"]
    MYSQL[(«container» MySQL 8<br/>tollvision)]
  end
  subgraph Client["«device» Control-room PC / Browser"]
    BR[Chrome / Edge]
  end
  EDGE -- "HTTPS POST /detections/event" --> NGINX
  BR -- "HTTPS + WSS" --> NGINX
  APIC -- "TCP 3306" --> MYSQL
```

---

## 12. Key Design Decisions

| Decision | Alternatives considered | Rationale |
|---|---|---|
| FastAPI | Django REST, Flask | Async, automatic OpenAPI docs, Pydantic validation, native WebSocket support. |
| SQLAlchemy 2.x ORM only | Raw SQL | Database-agnostic (SQLite ↔ MySQL), injection-safe. |
| DECIMAL for money | FLOAT | Avoids binary rounding errors in rupee arithmetic. |
| Denormalised `vehicle_number`, `owner_name` in transactions | Join only | Unregistered vehicles have no `vehicle_id`; receipts must remain historically correct even if owner changes. |
| YOLOv8n | YOLOv5, SSD, Faster R-CNN | Best speed/accuracy trade-off, anchor-free, easy Python API. |
| EasyOCR | Tesseract, PaddleOCR | Deep-learning based (CRAFT + CRNN), robust on scene text, pip-installable. |
| Two virtual lines for speed | Radar, optical flow, homography | No extra hardware; simple, explainable, calibratable. |
| Simulation mode | Hard dependency on torch | Lets the full system be demonstrated on any laptop. |
| WebSocket broadcast | Polling | Sub-second alerts with lower server load. |
| JWT stateless auth | Server sessions | Scales horizontally; works for SPA and AI node alike. |
