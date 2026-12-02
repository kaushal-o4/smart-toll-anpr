"""Analytics endpoints: overview charts, weekday x hour heatmap, forecasts."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_staff
from app.schemas.misc import AnalyticsOverview, HeatmapCell, Predictions
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"], dependencies=[Depends(require_staff)])


@router.get("/overview", response_model=AnalyticsOverview, summary="Revenue, violations, speeds, top vehicles, peaks")
def overview(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return analytics_service.overview(db, days)


@router.get("/heatmap", response_model=list[HeatmapCell], summary="Traffic heatmap (weekday x hour)")
def heatmap(days: int = Query(7, ge=1, le=365), db: Session = Depends(get_db)):
    return analytics_service.heatmap(db, days)


@router.get("/predictions", response_model=Predictions,
            summary="Revenue & traffic forecast (linear regression + weekday seasonality)")
def predictions(days_ahead: int = Query(7, ge=1, le=60), db: Session = Depends(get_db)):
    return analytics_service.predictions(db, days_ahead)
