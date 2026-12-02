# UI Mock-ups (Wireframes)

Low-fidelity wireframes of every page of the React frontend. **Real screenshots** of the running application should be saved in [`docs/screenshots/`](screenshots/) using the file names given under each page (PNG, 1440×900 recommended) — they are referenced from the README and Project Report.

Common layout (all pages after login): collapsible **sidebar** (groups Overview / Operations / Admin / Inbox), **top bar** with page title, global search, theme toggle (dark/light), notification bell with unread badge and user menu. Admin-only items (Users, Audit Logs) are hidden for operators.

```
┌──────────────┬───────────────────────────────────────────────────────────────┐
│ ◆ TollVision │  Page title                     [🔍 search]  ☾  🔔3  (A) admin ▾│
│──────────────│───────────────────────────────────────────────────────────────│
│ OVERVIEW     │                                                               │
│ ▣ Dashboard  │                                                               │
│ ▶ Live Camera│                  page content                                 │
│ ▤ Analytics  │                                                               │
│ OPERATIONS   │                                                               │
│ 🚗 Vehicles   │                                                               │
│ ₹ Transactions│                                                              │
│ ⚠ Violations │                                                               │
│ 👛 Wallet     │                                                               │
│ ADMIN        │                                                               │
│ 📄 Reports    │                                                               │
│ 👥 Users*     │                                                               │
│ 📜 Audit Logs*│                                                               │
│ ⚙ Settings   │                                                               │
│ INBOX        │                                                               │
│ 🔔 Notifications (3)                                                         │
└──────────────┴───────────────────────────────────────────────────────────────┘
                                          * admin only
```

---

## 1. Login — `/login` → `screenshots/login.png`
```
┌───────────────────────────────┬──────────────────────────────────────┐
│                               │        ◆ TollVision                  │
│   [ illustration: gantry      │        Sign in to your account       │
│     camera over highway ]     │                                      │
│                               │  Username or e-mail                  │
│   Barrier-free tolling        │  [ admin                       ]     │
│   powered by ANPR             │  Password                            │
│                               │  [ ••••••••               👁  ]      │
│   • YOLOv8 detection          │  [✓] Remember me   Forgot password?  │
│   • Real-time enforcement     │                                      │
│                               │  [        Sign in            ]       │
│                               │  Demo: admin/Admin@123 · operator/…  │
└───────────────────────────────┴──────────────────────────────────────┘
```
Validation errors inline; 401 → toast "Invalid credentials"; 429 → "Too many attempts, try again in a minute".

## 2. Forgot / Reset Password — `/forgot-password`, `/reset-password?token=…`
```
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ Forgot password              │   │ Reset password               │
│ E-mail [               ]     │   │ New password     [        ]  │
│ [ Send reset link ]          │   │ Confirm password [        ]  │
│ ← Back to login              │   │ [ Update password ]          │
└──────────────────────────────┘   └──────────────────────────────┘
```

## 3. Dashboard — `/dashboard` → `screenshots/dashboard.png`
```
┌────────────┬────────────┬────────────┬────────────┐  [⚡ Simulate 5 vehicles]
│ Vehicles   │ Revenue    │ Violations │ Cameras    │
│ 142  ▲8.4% │ ₹11,842 ▲  │ 13 (11 OS) │ 3 / 4 live │
├────────────┴────────────┴────────────┼────────────┤
│ Revenue – last 7 days (line/area)    │ Vehicle mix│
│  ╱╲    ╱╲╱‾‾╲                        │  (donut)   │
│ ╱  ╲__╱      ╲__                     │ Car 58%    │
├──────────────────────────────────────┼────────────┤
│ Hourly traffic today (bars, peaks    │ Alerts     │
│ 8–10 AM & 5–8 PM)  ▂▃▅█▇▅▃▂▃▅▇█▆▃    │ ⚠ Overspeed│
│                                      │ ⛔ Stolen   │
├──────────────────────────────────────┴────────────┤
│ Recent transactions                               │
│ TXN-ID        Plate       Type  Amount  Status    │
│ TXN…000123    MH12AB1234  CAR   76.70   ● SUCCESS │
│ TXN…000124    DL3CAF0001  TRUCK 389.40  ● PENDING │
└───────────────────────────────────────────────────┘
```
Pending payments counter links to Transactions filtered by PENDING. Cards and tables update live from WebSocket events.

## 4. Live Camera — `/live` → `screenshots/live_camera.png`
```
Camera: [CAM-01 Entry Lane 1 ▾]   ● ONLINE  30 fps 1920×1080   [⬆ Upload image] [⚡ Simulate]
┌──────────────────────────────────────────────┬───────────────────────────┐
│  MJPEG stream (annotated)                    │ Detection feed (live)     │
│   ───────── line 1 ─────────                 │ 09:40:10 CAM-03           │
│        ┌──────┐ ID7 car 0.93                 │ KA05MN4321 CAR 46 km/h ⚠  │
│        │ 🚗   │ KA05MN4321                   │ 09:39:58 CAM-01           │
│        └──────┘ 46 km/h (red)                │ MH12AB1234 CAR 27 km/h ✓  │
│   ───────── line 2 ─────────                 │ …                         │
└──────────────────────────────────────────────┴───────────────────────────┘
[CAM-01 ●] [CAM-02 ●] [CAM-03 ●] [CAM-04 ○ offline]   ← camera tiles / snapshots
```
Upload result dialog shows detected plate, class, confidence, resulting transaction and violations.

## 5. Vehicles — `/vehicles` → `screenshots/vehicles.png`
```
[🔍 plate / owner ]  Type [All ▾]  [ ] Blacklisted  [ ] Stolen         [+ Add vehicle]*
┌────────────┬──────────────┬──────┬────────────┬─────────┬─────────┬────────┬─────┐
│ Plate      │ Owner        │ Type │ Model      │ FASTag ₹│ Wallet ₹│ Flags  │  ⋮  │
├────────────┼──────────────┼──────┼────────────┼─────────┼─────────┼────────┼─────┤
│ MH12AB1234 │ Rohan Patil  │ CAR  │ Honda City │  423.30 │  150.00 │        │  ⋮  │
│ UP32GH7788 │ Amit Verma   │ SUV  │ Creta      │   12.00 │    0.00 │ ⛔ BL   │  ⋮  │
└────────────┴──────────────┴──────┴────────────┴─────────┴─────────┴────────┴─────┘
◀ 1 2 3 … 6 ▶     10 / page ▾
⋮ menu: View · Edit* · Recharge · Blacklist* · Mark stolen* · Delete*
```
Add/Edit opens a side sheet form (plate, owner, phone, e-mail, type, model, manufacturer, colour, RC, FASTag ID, balance, insurance, dates). View shows detail + recent passes.

## 6. Transactions — `/transactions` → `screenshots/transactions.png`
```
[🔍]  Status [All ▾]  Method [All ▾]  Type [All ▾]  From [📅] To [📅]     [⤓ Export]
┌──────────────────┬────────────┬──────┬──────┬──────┬──────┬────────┬────────┬───────┬────┐
│ TXN ID           │ Plate      │ Type │ Toll │ GST  │ Fine │ Total  │ Method │Status │    │
├──────────────────┼────────────┼──────┼──────┼──────┼──────┼────────┼────────┼───────┼────┤
│ TXN20261202-0123 │ MH12AB1234 │ CAR  │ 65.00│ 11.70│  0.00│  76.70 │ FASTAG │●SUCC. │ 🧾 │
│ TXN20261202-0124 │ DL3CAF0001 │TRUCK │330.00│ 59.40│  0.00│ 389.40 │ PENDING│●PEND. │ ₹  │
└──────────────────┴────────────┴──────┴──────┴──────┴──────┴────────┴────────┴───────┴────┘
```
Row click → detail drawer: evidence images, camera, speed, confidence, **QR receipt**, buttons *Download PDF*, *E-mail receipt*, *Settle (Cash / UPI)* for PENDING.

## 7. Violations — `/violations` → `screenshots/violations.png`
```
Type [All ▾] Status [UNPAID ▾] Severity [All ▾] From/To [📅]          [+ Manual fine]
┌──────────────────┬────────────┬───────────┬───────────┬────────┬─────────┬────────┬────────────┐
│ Violation ID     │ Plate      │ Type      │ Speed/Lim │ Fine ₹ │Severity │ Status │ Actions    │
├──────────────────┼────────────┼───────────┼───────────┼────────┼─────────┼────────┼────────────┤
│ VIO20261202-0045 │ KA05MN4321 │ OVERSPEED │ 46 / 30   │ 2100   │ MEDIUM  │ UNPAID │ Pay Waive* │
│ VIO20261202-0046 │ UP32GH7788 │BLACKLISTED│ —         │ 0      │ HIGH    │ UNPAID │ View       │
└──────────────────┴────────────┴───────────┴───────────┴────────┴─────────┴────────┴────────────┘
```
Detail dialog shows evidence image, camera, linked transaction. Waive requires a reason (admin only).

## 8. Wallet — `/wallet` → `screenshots/wallet.png`
```
[🔍 plate / owner]
┌────────────┬──────────────┬────────────┬────────────┬─────────────────┬───────────┐
│ Plate      │ Owner        │ FASTag ₹   │ Wallet ₹   │ Updated         │           │
│ MH12AB1234 │ Rohan Patil  │ 423.30     │ 150.00     │ 02-12 09:31     │[Recharge] │
└────────────┴──────────────┴────────────┴────────────┴─────────────────┴───────────┘
Recharge dialog: Amount [ 500 ]  Target (•) FASTag ( ) Wallet  Method [UPI ▾]  [Confirm]
History drawer: RECHARGE +500 → 923.30 · DEBIT −76.70 → 846.60 …
```

## 9. Reports — `/reports` → `screenshots/reports.png`
```
┌ Generate report ──────────────────────────────────────────────┐
│ Type [REVENUE ▾]  Format (•)PDF ( )Excel ( )CSV               │
│ From [2026-11-01]  To [2026-11-30]        [ Generate ]        │
└───────────────────────────────────────────────────────────────┘
History
│ Name                          │ Type    │ Format │ Range          │ By    │ ⤓ │
│ REVENUE 2026-11-01→2026-11-30 │ REVENUE │ PDF    │ 01-11 → 30-11  │ admin │ ⤓ │
```

## 10. Analytics — `/analytics` → `screenshots/analytics.png`
```
Range [30 days ▾]
┌ Revenue by day (area) ─────────────┐┌ Violations by type (bar) ───┐
└────────────────────────────────────┘└─────────────────────────────┘
┌ Speed distribution (histogram) ────┐┌ Top vehicles (table) ───────┐
└────────────────────────────────────┘└─────────────────────────────┘
┌ Traffic heat-map: day × hour (7×24) ────────────────────────────────┐
│ Mon ░░░▒▒▓█▓▒░░▒▓██▓▒░░                                             │
│ …                                                                   │
└─────────────────────────────────────────────────────────────────────┘
┌ Forecast next 7 days: revenue (line + shaded band), traffic ────────┐
│ method: linear-regression + weekday seasonality                     │
└─────────────────────────────────────────────────────────────────────┘
```

## 11. Users (admin) — `/users` → `screenshots/users.png`
```
Role [All ▾]                                                       [+ Add user]
│ Name                 │ Username │ E-mail                │ Role     │ Active │ Last login  │ ⋮ │
│ System Administrator │ admin    │ admin@tollvision.in   │ ADMIN    │  ◉     │ 02-12 09:14 │ ⋮ │
│ Toll Operator        │ operator │ operator@…            │ OPERATOR │  ◉     │ 01-12 18:02 │ ⋮ │
Tab: [Users] [Permissions matrix]
```

## 12. Settings — `/settings` → `screenshots/settings.png`
```
Tabs: [Toll & Enforcement] [Tariffs] [Cameras] [Profile / Appearance]
Plaza name          [TollVision Smart Plaza - NH48]
Speed limit (km/h)  [ 30 ]     GST %  [ 18 ]
Overspeed base fine [ 500 ]    Per km/h [ 100 ]               [ Save ]*
Tariffs: CAR [65] SUV [95] TRUCK [330] BUS [220] AUTO [35] BIKE 0 EMERGENCY 0
Cameras: CAM-01 … [Edit] [Delete]   [+ Add camera]*
```
Operators see values read-only.

## 13. Audit Logs (admin) — `/logs` → `screenshots/logs.png`
```
Action [All ▾]  User [All ▾]  From/To [📅]
│ Time            │ User     │ Action  │ Entity       │ Details        │ IP        │
│ 02-12 10:02:11  │ operator │ SETTLE  │ transaction  │ #5013 CASH     │ 127.0.0.1 │
│ 02-12 09:14:03  │ admin    │ LOGIN   │ user         │                │ 127.0.0.1 │
```

## 14. Notifications — `/notifications` → `screenshots/notifications.png`
```
[All] [Unread]                                             [✓ Mark all read]
● ⚠ Overspeed detected      KA05MN4321 at 46 km/h (limit 30)       2 min ago
● ⛔ Stolen vehicle detected UP14XY0042 at CAM-02                   5 min ago
  ℹ Insufficient balance    DL3CAF0001 — transaction pending       1 h ago
```

## 15. 404 — any unknown route
```
            404
   This lane doesn't exist.
     [ ← Back to dashboard ]
```

---

## Screenshot checklist (`docs/screenshots/`)
`login.png`, `dashboard.png`, `live_camera.png`, `vehicles.png`, `transactions.png`, `receipt.png` (PDF), `violations.png`, `wallet.png`, `reports.png`, `analytics.png`, `users.png`, `settings.png`, `logs.png`, `notifications.png`, `swagger.png`, `dark_mode.png`, `mobile.png`.
