"""Admin system endpoints: audit logs and runtime settings."""
from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_db, page_params, require_admin, require_staff
from app.models import User
from app.schemas.common import Page, PageParams
from app.schemas.misc import LogOut, SettingsMap, SettingsUpdate
from app.services import audit_service, settings_service
from app.utils.dates import end_exclusive, start_of

logs_router = APIRouter(prefix="/logs", tags=["Logs"])
settings_router = APIRouter(prefix="/settings", tags=["Settings"])


@logs_router.get("", response_model=Page[LogOut], summary="Audit log (admin)")
def list_logs(p: PageParams = Depends(page_params), action: str | None = Query(None),
              user_id: int | None = Query(None), date_from: date | None = Query(None),
              date_to: date | None = Query(None), db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return audit_service.list_logs(db, **p.model_dump(), action=action, user_id=user_id,
                                   date_from=start_of(date_from), date_to=end_exclusive(date_to))


@settings_router.get("", response_model=SettingsMap, summary="All runtime settings as {key: value}")
def get_settings(db: Session = Depends(get_db), _: User = Depends(require_staff)):
    return settings_service.get_all(db)


@settings_router.put("", response_model=SettingsMap, summary="Update settings (admin)")
def put_settings(body: SettingsUpdate, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(require_admin)):
    values = body.model_dump()
    result = settings_service.update(db, values)
    audit_service.log_action(db, "SETTINGS_UPDATE", "settings", None, values, user.id, client_ip(request))
    db.commit()
    return result
