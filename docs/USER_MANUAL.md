# User Manual

For plaza **Administrators** and **Operators** of TollVision. Page wireframes: [14_UI_MOCKUPS.md](14_UI_MOCKUPS.md).

| What you can do | Operator | Admin |
|---|:---:|:---:|
| View dashboard, live cameras, analytics | ✓ | ✓ |
| Search/view vehicles | ✓ | ✓ |
| Add / edit / delete vehicles, blacklist, mark stolen | | ✓ |
| View transactions, settle pending, print/e-mail receipts | ✓ | ✓ |
| View violations, record payment, add manual fine | ✓ | ✓ |
| Waive a violation | | ✓ |
| Recharge wallet / FASTag | ✓ | ✓ |
| Generate / download reports | ✓ | ✓ |
| Simulate / upload detections | ✓ | ✓ |
| Manage users, cameras, tariffs, settings; view audit logs | | ✓ |

---

## 1. Getting Started

### 1.1 Logging in
1. Open the TollVision URL (local: http://localhost:5173).
2. Enter your **username or e-mail** and password. Tick **Remember me** on a trusted PC to stay signed in for 7 days (otherwise 8 hours).
3. Click **Sign in**. After 5 failed attempts in a minute you must wait one minute.

Demo accounts: `admin / Admin@123`, `operator / Operator@123` (change these in real use).

### 1.2 Forgot password
Login page → **Forgot password?** → enter your e-mail → follow the reset link (in this demo the reset token is written to the server log; ask the administrator) → set a new password.

### 1.3 Layout
- **Sidebar**: navigation (collapse with the ☰ button; on mobile it slides in).
- **Bell icon**: unread notifications count; click to see latest alerts.
- **Moon/Sun**: dark / light theme.
- **User menu**: profile, logout.
- New transactions, violations and alerts appear **automatically** (real-time) — no need to refresh.

### 1.4 Tables (common to all list pages)
Search box (plate, owner, ID…), filter drop-downs, click a column header to sort, pagination at the bottom with page size selector. Click a row to open details.

---

## 2. Dashboard
Shows today's figures: vehicles passed, revenue, transactions, violations (with overspeed count), active cameras, pending payments, and % change vs yesterday. Below: revenue chart (last 7 days), hourly traffic, vehicle-type distribution, recent transactions and latest alerts.

- **Simulate**: click *Simulate vehicles* to generate demo vehicle passes (1–20). Useful for training and demonstrations.
- Click **Pending payments** to jump to pending transactions.

## 3. Live Camera
1. Choose a camera from the selector (CAM-01…CAM-04). Status, FPS and resolution are shown.
2. The video panel shows the annotated feed: boxes, track IDs, plate text and speed (red = over limit), with the two speed lines.
3. The **Detection feed** on the right lists recent detections with plate, class, speed and outcome.
4. **Upload image**: pick a photo of a vehicle → the system runs ANPR on it and processes the result like a real pass (a transaction is created). Use for testing.
5. An OFFLINE camera shows a placeholder; inform the administrator.

## 4. Vehicles
- **Search** by plate or owner; filter by type, blacklisted, stolen.
- **View**: owner details, FASTag and wallet balance, insurance, flags, recent passes.
- **Add vehicle** (admin): fill plate (e.g. `MH12AB1234`; spaces/hyphens are removed automatically), owner, contact, type, model, RC number, FASTag ID, opening FASTag balance, insurance details → **Save**. Duplicate plate/RC/FASTag IDs are rejected.
- **Edit / Delete** (admin): via the ⋮ menu. Deleting keeps historic transactions.
- **Blacklist** (admin): ⋮ → *Blacklist* → enter reason. Any future pass raises a **HIGH** alert and violation.
- **Mark stolen** (admin): ⋮ → *Mark stolen*. Future passes raise a HIGH alert for police follow-up. Undo with the same menu.

## 5. Transactions
Each vehicle pass creates one transaction: toll + 18 % GST + any overspeed fine.

| Status | Meaning |
|---|---|
| SUCCESS | Paid (FASTag, wallet, cash or UPI) or exempt (₹0) |
| PENDING | Not yet paid — insufficient balance, unregistered or unreadable plate |
| FAILED | Processing error |

Tasks:
- **Filter** by status, payment method, vehicle type, date range.
- **Receipt**: open a transaction → view receipt with QR code → *Download PDF* to print, or *E-mail receipt* (sends to the owner's e-mail — simulated in this version).
- **Settle a pending transaction**: filter *Status = PENDING* → open → *Settle* → choose **Cash** or **UPI** → confirm. Status becomes SUCCESS and the action is logged with your name.
  For an unregistered vehicle, verify the plate against the evidence image before settling.

## 6. Violations
Types: **OVERSPEED** (automatic), **DUPLICATE_PLATE** (same plate on two lanes within 10 s, or vehicle type differs from registration — possible cloned plate), **BLACKLISTED**, **STOLEN**, **MANUAL**.

- **Filter** by type, status (UNPAID / PAID / WAIVED), severity, date.
- **View** evidence image, speed vs limit, camera, linked transaction.
- **Record payment**: *Pay* → payment method → confirm → status PAID with timestamp.
- **Waive** (admin): *Waive* → enter reason (e.g. "Ambulance on duty") → status WAIVED.
- **Manual fine**: *+ Manual fine* → plate, description, amount, severity → save.

Overspeed fine = ₹500 + ₹100 for each km/h above the limit (max ₹5 000). Example: 40 km/h in a 30 km/h zone → ₹1 500.

For HIGH severity alerts (stolen/blacklisted): note the time and camera, inform the supervisor/police as per plaza SOP.

## 7. Wallet
Each vehicle has a FASTag balance and a backup wallet. Toll is taken from FASTag first, then the wallet.
1. Search the vehicle → **Recharge**.
2. Enter amount, choose target **FASTag** or **Wallet**, method **UPI / Cash / Card** → confirm.
3. New balances are shown; **History** lists every recharge, debit and refund with the balance after.

## 8. Reports
1. Choose **type**: Daily, Weekly, Monthly, Revenue, Violation, Vehicle.
2. Choose **format**: PDF (print), Excel (analysis), CSV (import elsewhere).
3. Choose **date range** → **Generate**. The file downloads and is saved in *History* for later download.

## 9. Analytics
Revenue by day, violations by type, speed distribution, top vehicles, peak hours, a day × hour **traffic heat-map**, and a 7-day **forecast** of revenue and traffic (with expected range). Change the period with the range selector. Use it to plan staff shifts for peak hours.

## 10. Notifications
Lists alerts (INFO, WARNING, ALERT, SUCCESS) with severity. Click to open the related record. *Mark as read* individually or **Mark all read**. Toggle *Unread* to see only new ones.

## 11. Administration (Admin only)

### 11.1 Users
- **Add user**: name, e-mail, username, password, role (ADMIN/OPERATOR), phone.
- **Edit**, **Activate/Deactivate** (deactivated users cannot log in), **Delete** (you cannot delete your own account).
- **Permissions** tab shows what each role can do.

### 11.2 Settings
- **Toll & enforcement**: plaza name, speed limit (km/h), GST %, overspeed base fine and per-km/h fine. Changes apply to new passes immediately.
- **Tariffs**: toll amount per vehicle type (Bike and Emergency are exempt).
- **Cameras**: add/edit/delete cameras (code, name, location, lane, FPS, resolution, stream URL); set MAINTENANCE when servicing a camera.

### 11.3 Audit logs
Every login, create/update/delete, settlement, waiver and SMS is recorded with user, time and IP. Filter by action, user and date to investigate disputes.

---

## 12. Daily Operating Checklist (Operator)
1. Log in at shift start; check **cameras** are ONLINE on the Dashboard / Live Camera page.
2. Watch alerts; respond to HIGH alerts immediately.
3. Clear **pending transactions** where the driver pays at the counter (Cash/UPI).
4. Record fine payments.
5. At shift end, generate a **Daily report** (PDF) and log out.

## 13. FAQ
- **A vehicle was charged but the driver says the plate is wrong.** Open the transaction, compare the evidence image; escalate to admin, who can waive any fine; toll refunds are handled outside the system in this version (a REFUND wallet entry type exists for future use).
- **Charts are empty.** No data in the selected range or backend not reachable — check with the administrator.
- **"Session expired".** Log in again (tokens expire after 8 h unless *Remember me*).
- **A camera is OFFLINE.** Report to admin; passes on that lane are not being recorded automatically.
