"""Dashboard endpoints: KPI cards and the small charts on the home page."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_staff
from app.repositories.repos import TransactionRepository
from app.schemas.misc import DashboardStats, DistributionPoint, HourlyPoint, NotificationOut, RevenuePoint
from app.schemas.transaction import TransactionOut
from app.services import analytics_service, notification_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"], dependencies=[Depends(require_staff)])


@router.get("/stats", response_model=DashboardStats, summary="Today's KPIs with change vs yesterday")
def stats(db: Session = Depends(get_db)):
    return analytics_service.dashboard_stats(db)


@router.get("/revenue-chart", response_model=list[RevenuePoint], summary="Daily revenue for the last N days")
def revenue_chart(days: int = Query(7, ge=1, le=365), db: Session = Depends(get_db)):
    return analytics_service.revenue_chart(db, days)


@router.get("/hourly-traffic", response_model=list[HourlyPoint], summary="Vehicles per hour today")
def hourly_traffic(db: Session = Depends(get_db)):
    return analytics_service.hourly_traffic(db)


@router.get("/vehicle-distribution", response_model=list[DistributionPoint],
            summary="Passes per vehicle type (last 30 days)")
def vehicle_distribution(days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return analytics_service.vehicle_distribution(db, days)


@router.get("/recent-transactions", response_model=list[TransactionOut], summary="Latest transactions")
def recent_transactions(limit: int = Query(8, ge=1, le=50), db: Session = Depends(get_db)):
    return TransactionRepository(db).recent(limit)


@router.get("/alerts", response_model=list[NotificationOut], summary="Latest warning/alert notifications")
def alerts(limit: int = Query(6, ge=1, le=50), db: Session = Depends(get_db)):
    return notification_service.recent_alerts(db, limit)
