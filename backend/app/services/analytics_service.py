"""Dashboard KPIs, analytics aggregations and revenue/traffic forecasting.

Aggregations are done with pandas in Python (not DB-specific SQL like
MySQL's HOUR() vs SQLite's strftime) so the code is portable across
databases. Data volumes (a few thousand rows per month) make this cheap.

Forecast method ("linear-regression+weekday-seasonality"):
  1. Fit a straight line y = a + b*t to daily totals with numpy.polyfit (trend).
  2. For each weekday, average the ratio actual/trend (seasonal factor),
     e.g. Mondays might be 1.12x the trend, Sundays 0.85x.
  3. Forecast = trend(t) * factor(weekday); 95% band = +/- 1.96 * std(residuals).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import CameraStatus, TransactionStatus
from app.models import Camera, Transaction, VehicleType, Violation
from app.utils.timeutil import LOCAL_TZ, local_now, local_to_utc

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SPEED_BUCKETS = [(0, 10), (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, None)]


def _midnight(d: datetime | date) -> datetime:
    return datetime(d.year, d.month, d.day)


def _today() -> datetime:
    """Local (plaza time zone) midnight of the current day, naive."""
    return _midnight(local_now())


def _txn_frame(db: Session, start: datetime, end: datetime | None = None) -> pd.DataFrame:
    """Load transactions between LOCAL datetimes `start`/`end` into a DataFrame.

    Stored timestamps are UTC; `created_at` in the frame is converted to local
    time so that days/hours match the plaza's calendar.
    """
    stmt = select(Transaction.created_at, Transaction.total_amount, Transaction.status, Transaction.speed_kmph,
                  Transaction.vehicle_number, Transaction.vehicle_type_code).where(
        Transaction.created_at >= local_to_utc(start))
    if end is not None:
        stmt = stmt.where(Transaction.created_at < local_to_utc(end))
    rows = db.execute(stmt).all()
    df = pd.DataFrame(rows, columns=["created_at", "total", "status", "speed", "vehicle_number", "type"])
    if df.empty:
        return df
    df["created_at"] = (pd.to_datetime(df["created_at"]).dt.tz_localize("UTC").dt.tz_convert(LOCAL_TZ)
                        .dt.tz_localize(None))
    df["total"] = df["total"].astype(float)
    df["paid"] = np.where(df["status"] == TransactionStatus.SUCCESS.value, df["total"], 0.0)
    return df


def _pct_change(now: float, before: float) -> float:
    """Percentage change, safe for a zero baseline."""
    if before == 0:
        return 100.0 if now > 0 else 0.0
    return round((now - before) / before * 100, 1)


# ---------------------------------------------------------------- dashboard
def dashboard_stats(db: Session) -> dict:
    """KPI cards. Change % compares today-so-far with yesterday up to the same clock time."""
    now = local_now()
    today = _midnight(now)
    today_utc = local_to_utc(today)
    yday = today - timedelta(days=1)
    df = _txn_frame(db, yday)
    t_df = df[df["created_at"] >= today] if not df.empty else df
    y_df = df[(df["created_at"] < yday + (now - today))] if not df.empty else df
    v_today = db.scalar(select(func.count(Violation.id)).where(Violation.created_at >= today_utc)) or 0
    over_today = db.scalar(select(func.count(Violation.id)).where(Violation.created_at >= today_utc,
                                                                  Violation.type == "OVERSPEED")) or 0
    total_cams = db.scalar(select(func.count(Camera.id))) or 0
    active = db.scalar(select(func.count(Camera.id)).where(Camera.status == CameraStatus.ONLINE.value)) or 0
    pending = db.scalar(select(func.count(Transaction.id)).where(
        Transaction.status == TransactionStatus.PENDING.value)) or 0
    rev_t = float(t_df["paid"].sum()) if not t_df.empty else 0.0
    rev_y = float(y_df["paid"].sum()) if not y_df.empty else 0.0
    veh_t = int(t_df["vehicle_number"].nunique()) if not t_df.empty else 0
    veh_y = int(y_df["vehicle_number"].nunique()) if not y_df.empty else 0
    return {"today_vehicles": veh_t, "today_revenue": round(rev_t, 2), "today_transactions": int(len(t_df)),
            "today_violations": v_today, "overspeed_today": over_today, "active_cameras": active,
            "total_cameras": total_cams, "pending_payments": pending,
            "revenue_change_pct": _pct_change(rev_t, rev_y), "vehicles_change_pct": _pct_change(veh_t, veh_y)}


def revenue_chart(db: Session, days: int) -> list[dict]:
    """Daily revenue + transaction count for the last `days` days (zero-filled)."""
    start = _today() - timedelta(days=days - 1)
    df = _txn_frame(db, start)
    dates = pd.date_range(start, periods=days, freq="D")
    if df.empty:
        return [{"date": d.strftime("%Y-%m-%d"), "revenue": 0.0, "transactions": 0} for d in dates]
    g = df.groupby(df["created_at"].dt.normalize()).agg(revenue=("paid", "sum"), transactions=("total", "size"))
    g = g.reindex(dates, fill_value=0)
    return [{"date": d.strftime("%Y-%m-%d"), "revenue": round(float(r.revenue), 2), "transactions": int(r.transactions)}
            for d, r in g.iterrows()]


def hourly_traffic(db: Session) -> list[dict]:
    """Vehicles per hour of the current day (0..23)."""
    df = _txn_frame(db, _today())
    counts = df["created_at"].dt.hour.value_counts() if not df.empty else pd.Series(dtype=int)
    return [{"hour": h, "vehicles": int(counts.get(h, 0))} for h in range(24)]


def vehicle_distribution(db: Session, days: int = 30) -> list[dict]:
    """Share of passes per vehicle type over the last `days` days."""
    start = _today() - timedelta(days=days - 1)
    counts = dict(db.execute(select(Transaction.vehicle_type_code, func.count(Transaction.id))
                             .where(Transaction.created_at >= local_to_utc(start)).group_by(Transaction.vehicle_type_code)).all())
    types = db.scalars(select(VehicleType).order_by(VehicleType.id)).all()
    return [{"type": t.code, "name": t.name, "count": int(counts.get(t.code, 0))} for t in types]


# ---------------------------------------------------------------- analytics
def overview(db: Session, days: int) -> dict:
    """Bundle of charts for the Analytics page."""
    start = _today() - timedelta(days=days - 1)
    df = _txn_frame(db, start)
    revenue = [{"date": r["date"], "revenue": r["revenue"]} for r in revenue_chart(db, days)]
    vio = dict(db.execute(select(Violation.type, func.count(Violation.id)).where(Violation.created_at >= local_to_utc(start))
                          .group_by(Violation.type)).all())
    from app.core.enums import ViolationType
    violations_by_type = [{"type": t.value, "count": int(vio.get(t.value, 0))} for t in ViolationType]
    speed_dist, top, peaks = [], [], []
    speeds = df["speed"].dropna() if not df.empty else pd.Series(dtype=float)
    for lo, hi in SPEED_BUCKETS:
        mask = (speeds >= lo) & ((speeds < hi) if hi is not None else True)
        speed_dist.append({"bucket": f"{lo}-{hi}" if hi is not None else f"{lo}+", "count": int(mask.sum())})
    if not df.empty:
        g = df.groupby("vehicle_number").agg(passes=("total", "size"), total_paid=("paid", "sum"))
        g = g.sort_values(["passes", "total_paid"], ascending=False).head(10)
        top = [{"vehicle_number": n, "passes": int(r.passes), "total_paid": round(float(r.total_paid), 2)}
               for n, r in g.iterrows()]
        hc = df["created_at"].dt.hour.value_counts()
        peaks = [{"hour": h, "vehicles": int(hc.get(h, 0))} for h in range(24)]
    else:
        peaks = [{"hour": h, "vehicles": 0} for h in range(24)]
    return {"revenue_by_day": revenue, "violations_by_type": violations_by_type, "speed_distribution": speed_dist,
            "top_vehicles": top, "peak_hours": peaks}


def heatmap(db: Session, days: int) -> list[dict]:
    """7x24 grid of vehicle counts by weekday and hour (Mon..Sun x 0..23)."""
    start = _today() - timedelta(days=days - 1)
    df = _txn_frame(db, start)
    grid = np.zeros((7, 24), dtype=int)
    if not df.empty:
        for (wd, hr), n in df.groupby([df["created_at"].dt.weekday, df["created_at"].dt.hour]).size().items():
            grid[int(wd), int(hr)] = int(n)
    return [{"day": DAY_NAMES[d], "hour": h, "count": int(grid[d, h])} for d in range(7) for h in range(24)]


def _forecast(series: pd.Series, days_ahead: int, skip: int = 1) -> tuple[np.ndarray, np.ndarray, list[date]]:
    """Linear trend x weekday seasonal factor. Returns (prediction, std_band, future_dates).

    `skip` = days between the last complete day and the first forecast day
    (1 = skip today, which is still in progress, and start tomorrow).
    """
    last = series.index[-1]
    future = [(last + pd.Timedelta(days=i + skip)).date() for i in range(1, days_ahead + 1)]
    y = series.to_numpy(dtype=float)
    n = len(y)
    if n < 3 or np.all(y == 0):
        mean = float(y.mean()) if n else 0.0
        return np.full(days_ahead, mean), np.full(days_ahead, mean * 0.2), future
    t = np.arange(n)
    slope, intercept = np.polyfit(t, y, 1)            # least-squares straight line
    trend = np.maximum(intercept + slope * t, 1e-6)
    ratio = pd.Series(y / trend, index=series.index)
    factors = ratio.groupby(series.index.weekday).mean().reindex(range(7), fill_value=1.0).to_numpy()
    fitted = trend * factors[series.index.weekday]
    sigma = float(np.std(y - fitted)) if n > 2 else 0.0
    tf = np.arange(n + skip, n + skip + days_ahead)
    trend_f = np.maximum(intercept + slope * tf, 0)
    pred = trend_f * factors[[d.weekday() for d in future]]
    return np.maximum(pred, 0), np.full(days_ahead, 1.96 * sigma), future


def predictions(db: Session, days_ahead: int, history_days: int = 60) -> dict:
    """Forecast revenue (with 95% band) and vehicle counts for the next `days_ahead` days."""
    today = _today()
    start = today - timedelta(days=history_days)
    df = _txn_frame(db, start, today)  # complete days only (today is partial)
    if df.empty:
        idx = pd.date_range(today - timedelta(days=7), periods=7, freq="D")
        rev = cnt = pd.Series(np.zeros(7), index=idx)
    else:
        daily = df.groupby(df["created_at"].dt.normalize()).agg(rev=("paid", "sum"), cnt=("total", "size"))
        first = daily.index.min()
        idx = pd.date_range(first, today - timedelta(days=1), freq="D")
        daily = daily.reindex(idx, fill_value=0)
        rev, cnt = daily["rev"], daily["cnt"]
    rp, rb, dates = _forecast(rev, days_ahead)
    cp, _, _ = _forecast(cnt.astype(float), days_ahead)
    return {"revenue": [{"date": d.isoformat(), "predicted": round(float(p), 2),
                         "lower": round(max(0.0, float(p - b)), 2), "upper": round(float(p + b), 2)}
                        for d, p, b in zip(dates, rp, rb)],
            "traffic": [{"date": d.isoformat(), "predicted_vehicles": int(round(float(p)))} for d, p in zip(dates, cp)],
            "method": "linear-regression+weekday-seasonality"}
