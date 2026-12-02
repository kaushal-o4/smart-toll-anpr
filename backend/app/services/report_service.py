"""Report generation: PDF (reportlab), Excel (openpyxl) and CSV.

Each report = a title, summary key/values and a table (headers + rows).
`_collect` builds that neutral structure from the DB; the three writers just
render it, so adding a new format or report type stays simple.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as cfg
from app.core.enums import ReportFormat, ReportType
from app.core.exceptions import NotFoundError
from app.models import Report, Transaction, Vehicle, Violation
from app.repositories.base import paginate
from app.repositories.repos import ReportRepository
from app.services.audit_service import log_action
from app.services.settings_service import get_rules
from app.utils.timeutil import local_day_start_utc, local_now, local_today, to_local

EXT = {"PDF": "pdf", "EXCEL": "xlsx", "CSV": "csv"}
MEDIA_TYPES = {"PDF": "application/pdf",
               "EXCEL": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
               "CSV": "text/csv"}
MAX_ROWS = 20000


@dataclass
class ReportData:
    title: str
    subtitle: str
    summary: list[tuple[str, str]] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)


def default_range(rtype: str, date_from: date | None, date_to: date | None) -> tuple[date, date]:
    """Fill missing dates: DAILY=today, WEEKLY=last 7 days, else last 30 days."""
    today = local_today()
    if date_to is None:
        date_to = today
    if date_from is None:
        span = {"DAILY": 0, "WEEKLY": 6}.get(rtype, 29)
        date_from = date_to - timedelta(days=span)
    return date_from, date_to


def _collect(db: Session, rtype: str, d1: date, d2: date) -> ReportData:
    """Query the DB and build the report content for the given type and range."""
    start, end = local_day_start_utc(d1), local_day_start_utc(d2 + timedelta(days=1))
    plaza = get_rules(db).plaza_name
    sub = f"{plaza} | {d1:%d-%b-%Y} to {d2:%d-%b-%Y}"
    if rtype == ReportType.VEHICLE.value:
        vs = db.scalars(select(Vehicle).order_by(Vehicle.vehicle_number)).unique().all()
        rows = [[v.vehicle_number, v.owner_name, v.vehicle_type.code, v.model or "", v.fastag_id or "",
                 float(v.fastag_balance), float(v.wallet_balance), "Yes" if v.is_blacklisted else "No",
                 "Yes" if v.is_stolen else "No"] for v in vs]
        return ReportData("Registered Vehicles Report", plaza,
                          [("Total vehicles", str(len(rows))),
                           ("Blacklisted", str(sum(1 for v in vs if v.is_blacklisted))),
                           ("Stolen", str(sum(1 for v in vs if v.is_stolen)))],
                          ["Vehicle No", "Owner", "Type", "Model", "FASTag", "FASTag Bal", "Wallet Bal",
                           "Blacklisted", "Stolen"], rows)
    if rtype == ReportType.VIOLATION.value:
        vs = db.scalars(select(Violation).where(Violation.created_at >= start, Violation.created_at < end)
                        .order_by(Violation.created_at).limit(MAX_ROWS)).unique().all()
        rows = [[v.violation_id, f"{to_local(v.created_at):%Y-%m-%d %H:%M}", v.vehicle_number, v.type, v.severity,
                 v.speed_kmph or "", float(v.fine_amount), v.status] for v in vs]
        total = sum(float(v.fine_amount) for v in vs)
        collected = sum(float(v.fine_amount) for v in vs if v.status == "PAID")
        return ReportData("Violations Report", sub,
                          [("Violations", str(len(rows))), ("Fines issued", f"Rs {total:,.2f}"),
                           ("Fines collected", f"Rs {collected:,.2f}"),
                           ("Overspeed", str(sum(1 for v in vs if v.type == 'OVERSPEED')))],
                          ["Violation ID", "Date", "Vehicle", "Type", "Severity", "Speed", "Fine", "Status"], rows)
    txns = db.scalars(select(Transaction).where(Transaction.created_at >= start, Transaction.created_at < end)
                      .order_by(Transaction.created_at).limit(MAX_ROWS)).unique().all()
    paid = [t for t in txns if t.status == "SUCCESS"]
    revenue = sum(float(t.total_amount) for t in paid)
    summary = [("Transactions", str(len(txns))), ("Successful", str(len(paid))),
               ("Pending", str(sum(1 for t in txns if t.status == 'PENDING'))), ("Revenue", f"Rs {revenue:,.2f}"),
               ("Toll", f"Rs {sum(float(t.toll_amount) for t in paid):,.2f}"),
               ("GST", f"Rs {sum(float(t.tax_amount) for t in paid):,.2f}"),
               ("Fines", f"Rs {sum(float(t.fine_amount) for t in paid):,.2f}")]
    if rtype == ReportType.REVENUE.value:
        by_day: dict[str, list[float]] = {}
        for t in txns:
            k = f"{to_local(t.created_at):%Y-%m-%d}"
            acc = by_day.setdefault(k, [0, 0, 0, 0, 0])
            acc[0] += 1
            if t.status == "SUCCESS":
                acc[1] += float(t.toll_amount); acc[2] += float(t.tax_amount)
                acc[3] += float(t.fine_amount); acc[4] += float(t.total_amount)
        rows = [[k, int(v[0]), round(v[1], 2), round(v[2], 2), round(v[3], 2), round(v[4], 2)]
                for k, v in sorted(by_day.items())]
        return ReportData("Revenue Report", sub, summary, ["Date", "Transactions", "Toll", "GST", "Fines", "Revenue"],
                          rows)
    title = {"DAILY": "Daily Collection Report", "WEEKLY": "Weekly Collection Report",
             "MONTHLY": "Monthly Collection Report"}.get(rtype, "Transactions Report")
    rows = [[t.txn_id, f"{to_local(t.created_at):%Y-%m-%d %H:%M}", t.vehicle_number, t.vehicle_type_code,
             float(t.toll_amount), float(t.tax_amount), float(t.fine_amount), float(t.total_amount),
             t.payment_method, t.status] for t in txns]
    return ReportData(title, sub, summary, ["Txn ID", "Date", "Vehicle", "Type", "Toll", "GST", "Fine", "Total",
                                            "Method", "Status"], rows)


def _write_csv(data: ReportData, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([data.title]); w.writerow([data.subtitle])
        for k, v in data.summary:
            w.writerow([k, v])
        w.writerow([])
        w.writerow(data.headers)
        w.writerows(data.rows)


def _write_excel(data: ReportData, path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append([data.title]); ws["A1"].font = Font(size=14, bold=True)
    ws.append([data.subtitle])
    for k, v in data.summary:
        ws.append([k, v]); ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.append([])
    ws.append(data.headers)
    hdr = ws.max_row
    for c in range(1, len(data.headers) + 1):
        cell = ws.cell(hdr, c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E293B")
        cell.alignment = Alignment(horizontal="center")
    for r in data.rows:
        ws.append(r)
    for c in range(1, len(data.headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 16
    ws.freeze_panes = ws.cell(hdr + 1, 1)
    wb.save(path)


def _write_pdf(data: ReportData, path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24,
                            bottomMargin=24, title=data.title)
    styles = getSampleStyleSheet()
    story = [Paragraph(f"TollVision - {data.title}", styles["Title"]), Paragraph(data.subtitle, styles["Normal"]),
             Paragraph(f"Generated {local_now():%d-%b-%Y %H:%M} IST", styles["Normal"]), Spacer(1, 10)]
    if data.summary:
        st = Table([[k, v] for k, v in data.summary], hAlign="LEFT")
        st.setStyle(TableStyle([("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
        story += [st, Spacer(1, 12)]
    body = [data.headers] + [[f"{c:,.2f}" if isinstance(c, float) else str(c) for c in r] for r in data.rows[:3000]]
    t = Table(body, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1"))]))
    story.append(t)
    if len(data.rows) > 3000:
        story.append(Paragraph(f"... {len(data.rows) - 3000} more rows (use Excel/CSV for full data)", styles["Normal"]))
    doc.build(story)


WRITERS = {"PDF": _write_pdf, "EXCEL": _write_excel, "CSV": _write_csv}


def generate(db: Session, rtype: ReportType, fmt: ReportFormat, date_from: date | None, date_to: date | None,
             user_id: int, ip: str | None) -> Report:
    """Build the report file on disk and store its metadata row."""
    rt, ft = str(rtype.value), str(fmt.value)
    d1, d2 = default_range(rt, date_from, date_to)
    data = _collect(db, rt, d1, d2)
    out_dir = Path(cfg.REPORTS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{rt.lower()}_{d1:%Y%m%d}_{d2:%Y%m%d}_{local_now():%H%M%S%f}.{EXT[ft]}"
    WRITERS[ft](data, out_dir / fname)
    rep = Report(name=f"{data.title} ({d1:%d %b} - {d2:%d %b %Y})", report_type=rt, format=ft, date_from=d1,
                 date_to=d2, file_path=fname, generated_by=user_id)
    ReportRepository(db).add(rep)
    log_action(db, "REPORT_GENERATE", "report", rep.id, {"type": rt, "format": ft}, user_id, ip)
    db.commit()
    return rep


def download_url(rep: Report) -> str:
    return f"/api/v1/reports/{rep.id}/download"


def list_reports(db: Session, *, page: int, page_size: int, search: str | None, sort_by: str | None,
                 sort_order: str) -> dict:
    data = paginate(db, select(Report), page=page, page_size=page_size, search=search,
                    search_columns=[Report.name, Report.report_type], sort_by=sort_by, sort_order=sort_order,
                    default_sort=Report.id, sortable={"created_at": Report.created_at, "id": Report.id})
    data["items"] = [{**{c: getattr(r, c) for c in ("id", "name", "report_type", "format", "date_from", "date_to",
                                                    "generated_by", "created_at")}, "download_url": download_url(r)}
                     for r in data["items"]]
    return data


def file_for(db: Session, report_id: int) -> tuple[Path, str, str]:
    """Resolve a report's file safely (only inside REPORTS_DIR). Returns (path, media_type, filename)."""
    rep = ReportRepository(db).get(report_id)
    if not rep:
        raise NotFoundError("Report not found")
    base = Path(cfg.REPORTS_DIR).resolve()
    path = (base / Path(rep.file_path).name).resolve()
    if base not in path.parents or not path.exists():
        raise NotFoundError("Report file is no longer available")
    return path, MEDIA_TYPES[rep.format], path.name


