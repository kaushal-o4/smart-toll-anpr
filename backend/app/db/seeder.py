"""Deterministic demo-data seeder.

Runs on startup when the DB is empty:
  * reference data: users, vehicle types, cameras, settings, ~60 vehicles + wallets
  * ~30 days of realistic history: 80-200 passes/day with morning (8-10) and
    evening (17-20) peaks, ~8% overspeed, some pending payments, blacklisted
    passes, cloned-plate alerts, notifications, wallet ledger and audit logs.

A fixed random seed (SEED_RANDOM_SEED) makes the data reproducible, so the
charts look the same on every fresh install (dates are relative to today).
"""
from __future__ import annotations

import logging
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings as cfg
from app.core.security import hash_password
from app.db import seed_data as S
from app.models import (AuditLog, Camera, Notification, Setting, Transaction, User, Vehicle, VehicleType,
                        Violation, Wallet, WalletTransaction)
from app.services.fine_service import overspeed_fine
from app.services.settings_service import get_rules
from app.utils.ids import business_code
from app.utils.timeutil import local_now, local_to_utc, local_today, utcnow

logger = logging.getLogger("tollvision.seed")
TWO = Decimal("0.01")

FIRST = ["Aditya", "Rohan", "Kavya", "Ishaan", "Meera", "Arjun", "Diya", "Kabir", "Saanvi", "Vivaan", "Nisha",
         "Siddharth", "Tanvi", "Yash", "Neha", "Karan", "Riya", "Omkar", "Shruti", "Manish", "Fatima", "Joseph",
         "Harpreet", "Lakshmi", "Suresh", "Anil", "Deepa", "Gaurav", "Pallavi", "Ritesh"]
LAST = ["Sharma", "Patil", "Reddy", "Iyer", "Khan", "Gupta", "Joshi", "Menon", "Chavan", "Mehta", "Das", "Rao",
        "Singh", "Pawar", "Bose", "Naidu", "Fernandes", "Gill", "Pillai", "Verma"]
STATES = ["MH"] * 6 + ["KA", "GJ", "DL", "TN", "TS", "UP", "RJ", "MP", "KL", "HR", "PB", "WB", "GA"]
MODELS = {
    "CAR": [("Swift", "Maruti Suzuki"), ("i20", "Hyundai"), ("City", "Honda"), ("Altroz", "Tata Motors"),
            ("Dzire", "Maruti Suzuki"), ("Verna", "Hyundai"), ("Glanza", "Toyota")],
    "SUV": [("Creta", "Hyundai"), ("Scorpio-N", "Mahindra"), ("Fortuner", "Toyota"), ("Seltos", "Kia"),
            ("Harrier", "Tata Motors"), ("Brezza", "Maruti Suzuki")],
    "TRUCK": [("Prima 4028", "Tata Motors"), ("Ecomet 1615", "Ashok Leyland"), ("BharatBenz 1917", "Daimler")],
    "BUS": [("Starbus", "Tata Motors"), ("Lynx", "Ashok Leyland"), ("Volvo 9600", "Volvo")],
    "BIKE": [("Splendor+", "Hero"), ("Pulsar 150", "Bajaj"), ("Classic 350", "Royal Enfield"), ("Jupiter", "TVS")],
    "AUTO_RICKSHAW": [("RE Compact", "Bajaj"), ("Ape City", "Piaggio")],
    "EMERGENCY": [("Traveller Ambulance", "Force Motors")],
}
COLORS = ["White", "Silver", "Black", "Grey", "Red", "Blue", "Brown", "Maroon"]
TYPE_WEIGHTS = {"CAR": 46, "SUV": 18, "BIKE": 12, "TRUCK": 8, "BUS": 5, "AUTO_RICKSHAW": 9, "EMERGENCY": 2}
# relative traffic by hour: night trough, 8-10 am and 5-8 pm peaks
HOUR_WEIGHTS = [0.6, 0.4, 0.3, 0.3, 0.5, 1.0, 2.0, 3.5, 6.0, 6.5, 5.0, 3.5, 3.2, 3.0, 3.0, 3.3, 4.0, 6.0, 6.8,
                6.2, 5.0, 3.0, 1.8, 1.0]
WEEKDAY_FACTOR = [1.0, 0.95, 0.97, 1.0, 1.12, 1.18, 0.88]  # Mon..Sun


def _plate(r: random.Random) -> str:
    """Random realistic Indian plate (standard series)."""
    series = "".join(r.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(r.choice((1, 2, 2, 2))))
    return f"{r.choice(STATES)}{r.randint(1, 48):02d}{series}{r.randint(1, 9999):04d}"


# ---------------------------------------------------------------- reference data
def seed_reference(db: Session, r: random.Random) -> None:
    """Insert users, types, cameras, settings and vehicles that are missing (idempotent)."""
    for username, pw, name, email, role, phone in S.USERS:
        if not db.scalar(select(User).where(User.username == username)):
            db.add(User(username=username, hashed_password=hash_password(pw), full_name=name, email=email,
                        role=role, phone=phone, is_active=True))
    for code, name, toll, exempt in S.VEHICLE_TYPES:
        if not db.scalar(select(VehicleType).where(VehicleType.code == code)):
            db.add(VehicleType(code=code, name=name, toll_amount=Decimal(toll), is_exempt=exempt))
    for code, name, loc, lane, status, fps, res in S.CAMERAS:
        if not db.scalar(select(Camera).where(Camera.code == code)):
            db.add(Camera(code=code, name=name, location=loc, lane=lane, status=status, fps=fps, resolution=res,
                          last_heartbeat=utcnow() if status == "ONLINE" else utcnow() - timedelta(hours=5)))
    for k, v in S.SETTINGS.items():
        if not db.scalar(select(Setting).where(Setting.key == k)):
            db.add(Setting(key=k, value=v))
    db.flush()
    for cam in db.scalars(select(Camera)).all():
        cam.stream_url = cam.stream_url or f"/api/v1/cameras/{cam.id}/stream"

    types = {t.code: t for t in db.scalars(select(VehicleType)).all()}
    existing = set(db.scalars(select(Vehicle.vehicle_number)).all())
    today = local_today()
    for i, (num, owner, phone, email, tcode, model, maker, color, fb, wb, bl, st) in enumerate(S.FIXED_VEHICLES):
        if num in existing:
            continue
        db.add(Vehicle(vehicle_number=num, owner_name=owner, owner_phone=phone, owner_email=email,
                       vehicle_type_id=types[tcode].id, model=model, manufacturer=maker, color=color,
                       rc_number=f"RC{num}", fastag_id=f"FT{34161000 + i:08d}", fastag_balance=Decimal(fb),
                       insurance_number=f"INS{2026000 + i}", insurance_expiry=today + timedelta(days=200 + 10 * i),
                       registration_date=date(2019 + i % 6, 1 + i % 12, 1 + i % 27), is_blacklisted=bl,
                       is_stolen=st, wallet=Wallet(balance=Decimal(wb))))
        existing.add(num)
    # generated vehicles up to 60
    target, n = 60, len(existing)
    codes, weights = list(TYPE_WEIGHTS), list(TYPE_WEIGHTS.values())
    idx = 100
    while n < target:
        num = _plate(r)
        if num in existing:
            continue
        tcode = r.choices(codes, weights)[0]
        model, maker = r.choice(MODELS[tcode])
        low = r.random() < 0.08
        fb = Decimal(r.randint(10, 150)) if low else Decimal(r.choice([500, 800, 1000, 1500, 2000, 3000, 5000]))
        if tcode in ("TRUCK", "BUS") and not low:
            fb *= 3
        name = f"{r.choice(FIRST)} {r.choice(LAST)}"
        db.add(Vehicle(vehicle_number=num, owner_name=name, owner_phone=f"+919{r.randint(100000000, 999999999)}",
                       owner_email=f"{name.lower().replace(' ', '.')}{r.randint(1, 99)}@example.com",
                       vehicle_type_id=types[tcode].id, model=model, manufacturer=maker, color=r.choice(COLORS),
                       rc_number=f"RC{num}", fastag_id=f"FT{34162000 + idx:08d}", fastag_balance=fb,
                       insurance_number=f"INS{2027000 + idx}",
                       insurance_expiry=today + timedelta(days=r.randint(-30, 600)),
                       registration_date=today - timedelta(days=r.randint(200, 3600)),
                       is_blacklisted=False, is_stolen=False,
                       wallet=Wallet(balance=Decimal(r.randint(0, 60)) if low else Decimal(r.choice([0, 200, 500, 1000])))))
        existing.add(num)
        n += 1
        idx += 1
    db.flush()
    # make sure the demo has exactly 3 blacklisted and 2 stolen vehicles
    vs = db.scalars(select(Vehicle).order_by(Vehicle.id)).unique().all()
    need_bl = 3 - sum(v.is_blacklisted for v in vs)
    need_st = 2 - sum(v.is_stolen for v in vs)
    for v in vs[len(S.FIXED_VEHICLES):]:
        if need_bl > 0 and not v.is_stolen:
            v.is_blacklisted, need_bl = True, need_bl - 1
        elif need_st > 0 and not v.is_blacklisted:
            v.is_stolen, need_st = True, need_st - 1
    db.commit()


# ---------------------------------------------------------------- history
def seed_history(db: Session, r: random.Random, days: int) -> None:
    """Generate `days` days of transactions, violations, notifications, ledger and logs."""
    rules = get_rules(db)
    vehicles = list(db.scalars(select(Vehicle)).unique().all())
    types = {t.code: t for t in db.scalars(select(VehicleType)).all()}
    cams = {c.code: c for c in db.scalars(select(Camera)).all()}
    users = list(db.scalars(select(User)).all())
    # frequent commuters pass more often (Zipf-like weights)
    vweights = [1.0 / (1 + (i % 25)) ** 0.6 for i in range(len(vehicles))]
    # History is generated in plaza-local time (so peaks land at 8-10 am / 5-8 pm IST)
    # and converted to UTC with U() before storing.
    U = local_to_utc
    now = local_now()
    today = datetime(now.year, now.month, now.day)
    codes, tweights = list(TYPE_WEIGHTS), list(TYPE_WEIGHTS.values())
    visitors = [_plate(r) for _ in range(150)]  # unregistered vehicles that recur
    notif_count = 0

    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        base = r.randint(80, 200) * WEEKDAY_FACTOR[day.weekday()] * (1 + 0.006 * (days - offset))  # mild growth
        hours = list(range(24))
        if offset == 0:  # today: only up to the current time
            hours = list(range(now.hour + 1))
        hw = [HOUR_WEIGHTS[h] for h in hours]
        frac = sum(hw) / sum(HOUR_WEIGHTS)
        n_txn = max(1, int(base * frac))
        cam_codes = ["CAM-01", "CAM-02", "CAM-03"] + (["CAM-04"] if offset > 1 else [])
        day_txns: list[tuple[Transaction, dict]] = []
        for _ in range(n_txn):
            h = r.choices(hours, hw)[0]
            ts = day + timedelta(hours=h, minutes=r.randint(0, 59), seconds=r.randint(0, 59))
            if offset == 0 and ts > now:
                ts = now - timedelta(seconds=r.randint(1, 600))
            registered = r.random() < 0.88
            veh = r.choices(vehicles, vweights)[0] if registered else None
            vtype = veh.vehicle_type if veh else types[r.choices(codes, tweights)[0]]
            speed = round(r.uniform(31, 68), 1) if r.random() < 0.08 else round(min(30.0, max(6.0, r.gauss(22, 5))), 1)
            if vtype.code == "EMERGENCY":
                speed = round(r.uniform(28, 55), 1)
            fine, sev = (overspeed_fine(speed, rules) if speed > rules.speed_limit and vtype.code != "EMERGENCY"
                         else (Decimal("0"), None))
            toll = Decimal("0") if vtype.is_exempt else Decimal(vtype.toll_amount)
            tax = (toll * Decimal(str(rules.gst_percent)) / 100).quantize(TWO)
            total = (toll + tax + fine).quantize(TWO)
            roll = r.random()
            if veh is None:
                status, method = (("PENDING", "PENDING") if roll < 0.55 else ("SUCCESS", r.choice(["CASH", "UPI"])))
                if total == 0:
                    status, method = "SUCCESS", "CASH"
            elif total == 0 or roll < 0.92:
                status, method = "SUCCESS", "FASTAG"
            elif roll < 0.97:
                status, method = "SUCCESS", "WALLET"
            else:
                status, method = ("PENDING", "PENDING") if offset < 4 else ("SUCCESS", r.choice(["CASH", "UPI"]))
            cam = cams[r.choice(cam_codes)]
            t = Transaction(txn_id=f"TMP{r.random()}", vehicle_id=veh.id if veh else None,
                            vehicle_number=veh.vehicle_number if veh else r.choice(visitors),
                            owner_name=veh.owner_name if veh else "UNKNOWN", vehicle_type_code=vtype.code,
                            camera_id=cam.id, toll_amount=toll.quantize(TWO), tax_amount=tax, fine_amount=fine,
                            total_amount=total, payment_method=method, status=status,
                            balance_after=(Decimal(r.randint(50, 4000)) if veh else None), speed_kmph=speed,
                            confidence=round(r.uniform(0.82, 0.99), 3), created_at=U(ts))
            day_txns.append((t, {"veh": veh, "fine": fine, "sev": sev, "cam": cam}))
        db.add_all([t for t, _ in day_txns])
        db.flush()
        for t, meta in day_txns:
            t.txn_id = business_code("TXN", t.id, t.created_at)
            t.qr_code = (f"TOLLVISION|{t.txn_id}|{t.vehicle_number}|{t.total_amount:.2f}|{t.status}|"
                         f"{t.created_at:%Y%m%d%H%M%S}")
            veh, cam = meta["veh"], meta["cam"]
            vios = []
            if meta["fine"] > 0:
                vios.append(("OVERSPEED", f"Overspeeding: {t.speed_kmph:.1f} km/h in a {rules.speed_limit:.0f} km/h zone",
                             meta["fine"], meta["sev"].value, t.speed_kmph, rules.speed_limit))
            if veh is not None and (veh.is_blacklisted or veh.is_stolen) and r.random() < 0.5:
                label = "STOLEN" if veh.is_stolen else "BLACKLISTED"
                vios.append((label, f"{label} vehicle {veh.vehicle_number} detected at {cam.name} ({cam.code})",
                             Decimal("0"), "HIGH", None, None))
            if r.random() < 0.004:
                vios.append(("DUPLICATE_PLATE", f"Plate {t.vehicle_number} seen at two lanes within 10s - possible "
                                                "cloned plate", Decimal("0"), "HIGH", None, None))
            for vtype_, desc, fine, sev, spd, lim in vios:
                paid = vtype_ == "OVERSPEED" and t.status == "SUCCESS"
                status = "PAID" if paid else ("WAIVED" if r.random() < 0.03 else "UNPAID")
                v = Violation(violation_id=f"TMP{r.random()}", vehicle_id=t.vehicle_id, vehicle_number=t.vehicle_number,
                              owner_name=t.owner_name, type=vtype_, description=desc, speed_kmph=spd, speed_limit=lim,
                              fine_amount=fine, status=status, severity=sev, camera_id=cam.id, transaction_id=t.id,
                              created_at=t.created_at, paid_at=t.created_at if paid else None)
                db.add(v)
                db.flush()
                v.violation_id = business_code("VIO", v.id, v.created_at)
                if offset <= 3 and (sev == "HIGH" or r.random() < 0.3):
                    kind = "ALERT" if sev == "HIGH" else "WARNING"
                    title = {"OVERSPEED": "Overspeed violation", "BLACKLISTED": "BLACKLISTED vehicle detected!",
                             "STOLEN": "STOLEN vehicle detected!", "DUPLICATE_PLATE": "Possible cloned number plate"}[vtype_]
                    db.add(Notification(title=title, message=f"{t.vehicle_number}: {desc}", type=kind, severity=sev,
                                        is_read=offset > 0, link=f"/violations/{v.id}", created_at=t.created_at))
                    notif_count += 1
            if t.status == "PENDING" and offset <= 1 and r.random() < 0.5:
                db.add(Notification(title="Payment pending" if veh else "Unregistered vehicle",
                                    message=f"{t.vehicle_number}: Rs {t.total_amount} pending ({t.txn_id}).",
                                    type="WARNING", severity="MEDIUM", is_read=offset > 0,
                                    link=f"/transactions/{t.id}", created_at=t.created_at))
                notif_count += 1
        # daily audit logs (staff logins, a few admin actions)
        for u in users:
            if r.random() < 0.85:
                db.add(AuditLog(user_id=u.id, action="LOGIN", entity="user", entity_id=str(u.id),
                                details='{"remember_me": false}', ip_address=f"192.168.1.{10 + u.id}",
                                created_at=U(day + timedelta(hours=r.choice([7, 8, 9, 14]), minutes=r.randint(0, 59)))))
        if r.random() < 0.4:
            db.add(AuditLog(user_id=users[0].id, action="REPORT_GENERATE", entity="report", entity_id=None,
                            details='{"type": "DAILY", "format": "PDF"}', ip_address="192.168.1.11",
                            created_at=U(day + timedelta(hours=21))))
        db.commit()

    # wallet ledger: a few recharges per vehicle over the period
    for v in vehicles:
        if v.wallet is None:
            continue
        bal = Decimal("0")
        for k in range(r.randint(1, 3)):
            amt = Decimal(r.choice([200, 500, 1000]))
            bal += amt
            ts = today - timedelta(days=r.randint(1, days), hours=r.randint(0, 12))
            db.add(WalletTransaction(wallet_id=v.wallet.id, type="RECHARGE", amount=amt, balance_after=bal,
                                     reference=f"{r.choice(['WALLET', 'FASTAG'])} recharge via {r.choice(['UPI', 'CARD', 'CASH'])}",
                                     created_at=U(ts)))
        if r.random() < 0.3:
            amt = Decimal("76.70")
            db.add(WalletTransaction(wallet_id=v.wallet.id, type="DEBIT", amount=amt,
                                     balance_after=max(Decimal("0"), bal - amt), reference="Toll (wallet fallback)",
                                     created_at=U(today - timedelta(days=r.randint(0, 5)))))
    db.add(Notification(title="Camera CAM-04 OFFLINE", message="Exit Lane camera stopped sending heartbeats.",
                        type="WARNING", severity="MEDIUM", is_read=False, link="/live",
                        created_at=U(now - timedelta(hours=5))))
    db.add(Notification(title="System started", message="TollVision services are online. AI running.",
                        type="SUCCESS", severity="LOW", is_read=False, created_at=U(now - timedelta(minutes=2))))
    db.commit()
    logger.info("Seeded %s days of history (%s notifications)", days, notif_count + 2)


def seed_all(db: Session) -> None:
    """Entry point: seed reference data, then history if there are no transactions yet."""
    r = random.Random(cfg.SEED_RANDOM_SEED)
    seed_reference(db, r)
    if not db.scalar(select(func.count(Transaction.id))):
        seed_history(db, r, cfg.SEED_HISTORY_DAYS)

