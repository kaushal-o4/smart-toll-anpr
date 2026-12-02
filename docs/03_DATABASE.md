# Database Design

**DBMS:** MySQL 8.0 (production, InnoDB, `utf8mb4`) — SQLite 3 fallback for local development.
**Access layer:** SQLAlchemy 2.x ORM (no raw string SQL in application code).
**DDL file:** `database/schema.sql` &nbsp;|&nbsp; **Seed file:** `database/seed.sql`
**Database name:** `tollvision`

The ER diagram is in [02_SYSTEM_DESIGN.md §4](02_SYSTEM_DESIGN.md#4-entity-relationship-diagram).

---

## 1. Conventions
- Table names: plural `snake_case`. Every table has `id INT AUTO_INCREMENT PRIMARY KEY` and (except `settings`, `vehicle_types`) `created_at DATETIME DEFAULT CURRENT_TIMESTAMP`.
- Money: `DECIMAL(10,2)`. Speeds / confidences: `FLOAT`.
- Enumerations are stored as `VARCHAR` holding the exact contract string values (e.g. `'SUCCESS'`) — portable across SQLite and MySQL and readable in raw dumps; validity is enforced by the application (Python `Enum`) and optionally by `CHECK` constraints in MySQL 8.0.16+.
- Booleans: `TINYINT(1)` in MySQL (`BOOLEAN` alias).
- FK actions: `ON DELETE SET NULL` for history tables (transactions/violations keep history if a vehicle is deleted), `ON DELETE CASCADE` for owned children (wallet → wallet_transactions).

---

## 2. Table Specifications

### 2.1 `users`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK, AUTO_INCREMENT | |
| full_name | VARCHAR(120) | NOT NULL | |
| email | VARCHAR(160) | NOT NULL, UNIQUE | Login alternative |
| username | VARCHAR(60) | NOT NULL, UNIQUE | |
| hashed_password | VARCHAR(255) | NOT NULL | bcrypt hash (`$2b$12$…`) |
| role | VARCHAR(20) | NOT NULL, DEFAULT 'OPERATOR' | `ADMIN` / `OPERATOR` |
| is_active | BOOLEAN | NOT NULL, DEFAULT 1 | Deactivated users cannot log in |
| phone | VARCHAR(20) | NULL | |
| last_login | DATETIME | NULL | |
| created_at | DATETIME | DEFAULT CURRENT_TIMESTAMP | |
| updated_at | DATETIME | ON UPDATE CURRENT_TIMESTAMP | |

Indexes: `uq_users_email`, `uq_users_username`.

### 2.2 `vehicle_types`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK | |
| code | VARCHAR(20) | NOT NULL, UNIQUE | CAR, SUV, TRUCK, BUS, BIKE, AUTO_RICKSHAW, EMERGENCY |
| name | VARCHAR(60) | NOT NULL | Display name |
| toll_amount | DECIMAL(10,2) | NOT NULL, DEFAULT 0 | Base toll (₹) before GST |
| is_exempt | BOOLEAN | NOT NULL, DEFAULT 0 | BIKE, EMERGENCY = 1 |

### 2.3 `vehicles`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK | |
| vehicle_number | VARCHAR(15) | NOT NULL, UNIQUE, INDEX | Normalised plate, e.g. `MH12AB1234` |
| owner_name | VARCHAR(120) | NOT NULL | |
| owner_phone | VARCHAR(20) | NULL | SMS target |
| owner_email | VARCHAR(160) | NULL | Receipt target |
| vehicle_type_id | INT | NOT NULL, FK → vehicle_types.id | |
| model | VARCHAR(60) | NULL | e.g. "Creta" |
| manufacturer | VARCHAR(60) | NULL | e.g. "Hyundai" |
| color | VARCHAR(30) | NULL | |
| rc_number | VARCHAR(40) | UNIQUE | Registration certificate no. |
| fastag_id | VARCHAR(40) | UNIQUE | FASTag tag ID |
| fastag_balance | DECIMAL(10,2) | NOT NULL, DEFAULT 0 | |
| insurance_number | VARCHAR(40) | NULL | |
| insurance_expiry | DATE | NULL | |
| registration_date | DATE | NULL | |
| is_blacklisted | BOOLEAN | DEFAULT 0, INDEX | |
| is_stolen | BOOLEAN | DEFAULT 0, INDEX | |
| created_at / updated_at | DATETIME | | |

### 2.4 `wallets`
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| vehicle_id | INT | NOT NULL, UNIQUE, FK → vehicles.id ON DELETE CASCADE |
| balance | DECIMAL(10,2) | NOT NULL, DEFAULT 0 |
| updated_at | DATETIME | |

The `UNIQUE` on `vehicle_id` enforces a **1 : 1** relationship.

### 2.5 `wallet_transactions`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK | |
| wallet_id | INT | NOT NULL, FK → wallets.id ON DELETE CASCADE, INDEX | |
| type | VARCHAR(10) | NOT NULL | RECHARGE / DEBIT / REFUND |
| amount | DECIMAL(10,2) | NOT NULL, > 0 | |
| balance_after | DECIMAL(10,2) | NOT NULL | Running balance (ledger) |
| reference | VARCHAR(80) | NULL | txn_id or "UPI:…" |
| created_at | DATETIME | | |

### 2.6 `cameras`
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| code | VARCHAR(20) | NOT NULL, UNIQUE (e.g. `CAM-01`) |
| name | VARCHAR(80) | NOT NULL |
| location | VARCHAR(120) | NULL |
| lane | VARCHAR(20) | NULL |
| status | VARCHAR(15) | DEFAULT 'ONLINE' (ONLINE / OFFLINE / MAINTENANCE) |
| fps | INT | DEFAULT 30 |
| resolution | VARCHAR(20) | DEFAULT '1920x1080' |
| stream_url | VARCHAR(255) | NULL |
| last_heartbeat | DATETIME | NULL |
| created_at | DATETIME | |

### 2.7 `transactions`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK | |
| txn_id | VARCHAR(30) | NOT NULL, UNIQUE | `TXN20261202-000123` |
| vehicle_id | INT | NULL, FK → vehicles.id ON DELETE SET NULL | NULL for unregistered |
| vehicle_number | VARCHAR(15) | NOT NULL, INDEX | Snapshot of plate |
| owner_name | VARCHAR(120) | | `UNKNOWN` if unregistered |
| vehicle_type_code | VARCHAR(20) | | Snapshot |
| camera_id | INT | FK → cameras.id ON DELETE SET NULL | |
| toll_amount | DECIMAL(10,2) | NOT NULL | |
| tax_amount | DECIMAL(10,2) | NOT NULL | 18 % of toll |
| fine_amount | DECIMAL(10,2) | DEFAULT 0 | Overspeed fine attached to this pass |
| total_amount | DECIMAL(10,2) | NOT NULL | toll + tax + fine |
| payment_method | VARCHAR(10) | | FASTAG / WALLET / CASH / UPI / PENDING |
| status | VARCHAR(10) | NOT NULL, INDEX | SUCCESS / PENDING / FAILED |
| balance_after | DECIMAL(10,2) | NULL | Balance of the debited source |
| speed_kmph | FLOAT | NULL | |
| plate_image_path | VARCHAR(255) | NULL | relative to `/media` |
| vehicle_image_path | VARCHAR(255) | NULL | |
| confidence | FLOAT | NULL | detection confidence 0–1 |
| qr_code | TEXT | NULL | QR payload string |
| created_at | DATETIME | INDEX | |

Composite index recommended: `ix_txn_status_created (status, created_at)` for dashboard/pending queries.

### 2.8 `violations`
| Column | Type | Constraints | Description |
|---|---|---|---|
| id | INT | PK | |
| violation_id | VARCHAR(30) | NOT NULL, UNIQUE | `VIO20261202-000045` |
| vehicle_id | INT | NULL, FK → vehicles.id ON DELETE SET NULL | |
| vehicle_number | VARCHAR(15) | NOT NULL, INDEX | |
| type | VARCHAR(20) | NOT NULL | OVERSPEED / DUPLICATE_PLATE / BLACKLISTED / STOLEN / MANUAL |
| description | VARCHAR(255) | | |
| speed_kmph | FLOAT | NULL | |
| speed_limit | FLOAT | NULL | Limit in force at that moment |
| fine_amount | DECIMAL(10,2) | DEFAULT 0 | |
| status | VARCHAR(10) | DEFAULT 'UNPAID' | UNPAID / PAID / WAIVED |
| severity | VARCHAR(10) | DEFAULT 'MEDIUM' | LOW / MEDIUM / HIGH |
| evidence_image_path | VARCHAR(255) | NULL | |
| camera_id | INT | FK → cameras.id | |
| transaction_id | INT | NULL, FK → transactions.id ON DELETE SET NULL | |
| created_at | DATETIME | INDEX | |
| paid_at | DATETIME | NULL | |

### 2.9 `notifications`
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| title | VARCHAR(120) | NOT NULL |
| message | VARCHAR(500) | NOT NULL |
| type | VARCHAR(10) | INFO / WARNING / ALERT / SUCCESS |
| severity | VARCHAR(10) | LOW / MEDIUM / HIGH |
| is_read | BOOLEAN | DEFAULT 0, INDEX |
| user_id | INT | NULL, FK → users.id (NULL = broadcast to all) |
| link | VARCHAR(255) | NULL — frontend route, e.g. `/violations/12` |
| created_at | DATETIME | INDEX |

### 2.10 `logs` (audit log)
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| user_id | INT | NULL, FK → users.id ON DELETE SET NULL |
| action | VARCHAR(50) | NOT NULL (LOGIN, LOGIN_FAILED, CREATE, UPDATE, DELETE, SETTLE, WAIVE, SMS_SENT, …) |
| entity | VARCHAR(50) | e.g. `vehicle`, `transaction` |
| entity_id | VARCHAR(50) | |
| details | TEXT | JSON or free text |
| ip_address | VARCHAR(45) | IPv4/IPv6 |
| created_at | DATETIME | INDEX |

### 2.11 `reports`
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| name | VARCHAR(160) | |
| report_type | VARCHAR(15) | DAILY / WEEKLY / MONTHLY / REVENUE / VIOLATION / VEHICLE |
| format | VARCHAR(5) | PDF / EXCEL / CSV |
| date_from, date_to | DATE | |
| file_path | VARCHAR(255) | |
| generated_by | INT | FK → users.id |
| created_at | DATETIME | |

### 2.12 `settings`
| Column | Type | Constraints |
|---|---|---|
| id | INT | PK |
| key | VARCHAR(60) | NOT NULL, UNIQUE |
| value | VARCHAR(255) | NOT NULL |

Default keys: `SPEED_LIMIT_KMPH=30`, `GST_PERCENT=18`, `PLAZA_NAME`, `OVERSPEED_BASE_FINE=500`, `OVERSPEED_PER_KMPH=100`.
(`key` is a reserved word in MySQL — it is back-quoted in DDL; the ORM quotes it automatically.)

---

## 3. Sample DDL (excerpt of `database/schema.sql`)

```sql
CREATE DATABASE IF NOT EXISTS tollvision CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE tollvision;

CREATE TABLE vehicle_types (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  code        VARCHAR(20)  NOT NULL UNIQUE,
  name        VARCHAR(60)  NOT NULL,
  toll_amount DECIMAL(10,2) NOT NULL DEFAULT 0,
  is_exempt   BOOLEAN NOT NULL DEFAULT FALSE
) ENGINE=InnoDB;

CREATE TABLE vehicles (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  vehicle_number   VARCHAR(15) NOT NULL UNIQUE,
  owner_name       VARCHAR(120) NOT NULL,
  vehicle_type_id  INT NOT NULL,
  fastag_id        VARCHAR(40) UNIQUE,
  fastag_balance   DECIMAL(10,2) NOT NULL DEFAULT 0,
  is_blacklisted   BOOLEAN NOT NULL DEFAULT FALSE,
  is_stolen        BOOLEAN NOT NULL DEFAULT FALSE,
  -- ... remaining columns as per §2.3
  created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_vehicle_type FOREIGN KEY (vehicle_type_id) REFERENCES vehicle_types(id)
) ENGINE=InnoDB;

CREATE TABLE transactions (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  txn_id         VARCHAR(30) NOT NULL UNIQUE,
  vehicle_id     INT NULL,
  vehicle_number VARCHAR(15) NOT NULL,
  camera_id      INT NULL,
  toll_amount    DECIMAL(10,2) NOT NULL,
  tax_amount     DECIMAL(10,2) NOT NULL,
  fine_amount    DECIMAL(10,2) NOT NULL DEFAULT 0,
  total_amount   DECIMAL(10,2) NOT NULL,
  payment_method VARCHAR(10),
  status         VARCHAR(10) NOT NULL,
  -- ...
  created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_txn_vehicle_number (vehicle_number),
  INDEX ix_txn_created_at (created_at),
  INDEX ix_txn_status_created (status, created_at),
  CONSTRAINT fk_txn_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE SET NULL,
  CONSTRAINT fk_txn_camera  FOREIGN KEY (camera_id)  REFERENCES cameras(id)  ON DELETE SET NULL
) ENGINE=InnoDB;
```

---

## 4. Normalisation (up to 3NF)

**Functional dependencies (key examples)**
- `vehicles.id → vehicle_number, owner_name, vehicle_type_id, fastag_balance, …`
- `vehicle_types.id → code, name, toll_amount, is_exempt`
- `transactions.id → txn_id, vehicle_id, camera_id, amounts, status, …`

| Normal form | How it is satisfied |
|---|---|
| **1NF** | All attributes are atomic (no comma-separated lists; e.g. owner phone is one value, history is a separate table `wallet_transactions`); every table has a primary key. |
| **2NF** | All PKs are single-column surrogate keys, so no partial dependency on part of a composite key can exist. |
| **3NF** | No transitive dependencies on non-key attributes: toll amount depends on vehicle *type*, so it lives in `vehicle_types`, not repeated in `vehicles`; camera details live in `cameras`; wallet balance lives in `wallets` (1:1) rather than duplicating ledger data. |

**Deliberate, documented denormalisation (snapshot columns)** — `transactions.vehicle_number`, `owner_name`, `vehicle_type_code` and `violations.vehicle_number`:
1. An unregistered plate has **no** `vehicle_id`, yet the pass must be recorded.
2. Financial records must be **immutable history** — a receipt printed today must show the owner and class at the time of the pass even if the vehicle record changes later. This is the same pattern used in invoicing systems ("price at time of sale").
3. Avoids a join in the hottest dashboard queries.

`balance_after` in `wallet_transactions` and `transactions` is likewise a ledger snapshot, not a derivable value once later movements occur.

---

## 5. Indexing Strategy

| Index | Used by |
|---|---|
| `vehicles.vehicle_number` (unique) | ANPR lookup — every detection event |
| `transactions.created_at` | Dashboard "today", charts, reports, date filters |
| `transactions.vehicle_number` | Vehicle history, duplicate-plate check |
| `transactions(status, created_at)` | Pending payments count |
| `violations.created_at`, `violations.vehicle_number` | Violation lists and reports |
| `notifications.is_read` | Unread badge |
| `logs.created_at` | Audit log pagination |

---

## 6. Sample Queries

Written in SQL for clarity; in the application they are expressed with the SQLAlchemy ORM (shown for the first one).

**Q1. Today's revenue and vehicle count**
```sql
SELECT COUNT(*) AS vehicles, COALESCE(SUM(total_amount),0) AS revenue
FROM transactions
WHERE status = 'SUCCESS' AND created_at >= CURDATE();
```
```python
stmt = (select(func.count(Transaction.id), func.coalesce(func.sum(Transaction.total_amount), 0))
        .where(Transaction.status == "SUCCESS", Transaction.created_at >= today_start))
count, revenue = db.execute(stmt).one()
```

**Q2. Revenue per day for the last 7 days**
```sql
SELECT DATE(created_at) AS day, SUM(total_amount) AS revenue, COUNT(*) AS txns
FROM transactions
WHERE created_at >= CURDATE() - INTERVAL 6 DAY AND status = 'SUCCESS'
GROUP BY DATE(created_at) ORDER BY day;
```

**Q3. Hourly traffic today (peak-hour chart)**
```sql
SELECT HOUR(created_at) AS hour, COUNT(*) AS vehicles
FROM transactions WHERE created_at >= CURDATE()
GROUP BY HOUR(created_at) ORDER BY hour;
```

**Q4. Vehicle-type distribution**
```sql
SELECT vt.code, vt.name, COUNT(t.id) AS cnt
FROM vehicle_types vt LEFT JOIN transactions t ON t.vehicle_type_code = vt.code
GROUP BY vt.code, vt.name;
```

**Q5. Top 10 vehicles by toll paid**
```sql
SELECT vehicle_number, COUNT(*) AS passes, SUM(total_amount) AS total_paid
FROM transactions WHERE status = 'SUCCESS'
GROUP BY vehicle_number ORDER BY total_paid DESC LIMIT 10;
```

**Q6. Unpaid overspeed fines with owner details**
```sql
SELECT v.violation_id, v.vehicle_number, ve.owner_name, ve.owner_phone, v.speed_kmph, v.fine_amount
FROM violations v LEFT JOIN vehicles ve ON ve.id = v.vehicle_id
WHERE v.type = 'OVERSPEED' AND v.status = 'UNPAID'
ORDER BY v.created_at DESC;
```

**Q7. Duplicate-plate check (same plate, different camera, within 10 s)**
```sql
SELECT id FROM transactions
WHERE vehicle_number = :plate AND camera_id <> :camera_id
  AND created_at BETWEEN :ts - INTERVAL 10 SECOND AND :ts + INTERVAL 10 SECOND
LIMIT 1;
```

**Q8. Speed distribution buckets (10 km/h)**
```sql
SELECT CONCAT(FLOOR(speed_kmph/10)*10, '-', FLOOR(speed_kmph/10)*10+10) AS bucket, COUNT(*) AS cnt
FROM transactions WHERE speed_kmph IS NOT NULL
GROUP BY FLOOR(speed_kmph/10) ORDER BY FLOOR(speed_kmph/10);
```

**Q9. Day-of-week × hour heat-map**
```sql
SELECT DAYOFWEEK(created_at) AS dow, HOUR(created_at) AS hour, COUNT(*) AS cnt
FROM transactions WHERE created_at >= CURDATE() - INTERVAL 7 DAY
GROUP BY dow, hour;
```

**Q10. Atomic FASTag debit (concurrency-safe)**
```sql
START TRANSACTION;
SELECT fastag_balance FROM vehicles WHERE id = :vid FOR UPDATE;
UPDATE vehicles SET fastag_balance = fastag_balance - :amt WHERE id = :vid AND fastag_balance >= :amt;
INSERT INTO transactions (...) VALUES (...);
COMMIT;
```

---

## 7. Seed Data

Created automatically by the backend on first start-up when the database is empty, and also provided as `database/seed.sql` for MySQL.

| Data | Contents |
|---|---|
| Users | `admin / Admin@123` (ADMIN), `operator / Operator@123` (OPERATOR), plus one more operator |
| Vehicle types | 7 types — BIKE ₹0 (exempt), CAR ₹65, SUV ₹95, AUTO_RICKSHAW ₹35, BUS ₹220, TRUCK ₹330, EMERGENCY ₹0 (exempt) |
| Cameras | CAM-01 "Entry Lane 1" ONLINE 30 fps 1920×1080; CAM-02 "Entry Lane 2" ONLINE; CAM-03 "Speed Zone A" ONLINE; CAM-04 "Exit Lane" OFFLINE |
| Vehicles | ~60 vehicles with realistic plates from multiple states (MH, KA, DL, GJ, TN, UP, …) and BH-series; owners, models; 3 blacklisted, 2 stolen; a few with low balance to exercise PENDING flow |
| Wallets | One per vehicle with initial balances |
| Transactions | ~30 days of history, ~80–200 per day, hourly peaks 8–10 AM and 5–8 PM |
| Violations | ~8 % of passes overspeed plus some duplicate/blacklist events |
| Notifications & logs | Representative history so the UI is populated |
| Settings | Default values listed in §2.12 |

Seed passwords are bcrypt hashes; **change them before any real deployment**.

---

## 8. Backup & Maintenance (MySQL)
```bash
# daily logical backup
mysqldump -u tollvision -p --single-transaction --routines tollvision | gzip > tollvision_$(date +%F).sql.gz
# restore
gunzip < tollvision_2026-12-01.sql.gz | mysql -u tollvision -p tollvision
```
Archive transactions older than the statutory retention period into a yearly table or cold storage to keep indexes small.
