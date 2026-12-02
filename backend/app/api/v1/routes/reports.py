"""Report generation and download endpoints."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_staff
from app.models import User
from app.schemas.common import Page, PageParams
from app.schemas.misc import ReportGenerated, ReportGenerateRequest, ReportOut
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=Page[ReportOut], summary="History of generated reports")
def list_reports(p: PageParams = Depends(page_params), db: Session = Depends(get_db),
                 _: User = Depends(require_staff)):
    return report_service.list_reports(db, **p.model_dump())


@router.post("/generate", response_model=ReportGenerated, summary="Generate a PDF / Excel / CSV report",
             description="report_type: DAILY|WEEKLY|MONTHLY|REVENUE|VIOLATION|VEHICLE; format: PDF|EXCEL|CSV. "
                         "Missing dates default to today / last 7 / last 30 days.")
def generate(body: ReportGenerateRequest, request: Request, db: Session = Depends(get_db),
             user: User = Depends(require_staff)):
    rep = report_service.generate(db, body.report_type, body.format, body.date_from, body.date_to, user.id,
                                  client_ip(request))
    return {"id": rep.id, "download_url": report_service.download_url(rep)}


@router.get("/{report_id}/download", response_class=FileResponse, summary="Download a generated report file",
            description="Send the JWT as Bearer header, or as `?token=` for plain browser links.")
def download(report_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)):
    path, media_type, name = report_service.file_for(db, report_id)
    return FileResponse(path, media_type=media_type, filename=name)
