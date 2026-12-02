"""Aggregates every v1 route module under the /api/v1 prefix."""
from fastapi import APIRouter

from app.api.v1.routes import (analytics, auth, cameras, dashboard, detections, notifications, reports, system,
                               transactions, users, vehicles, violations, wallets)

api_router = APIRouter()
for r in (auth.router, dashboard.router, vehicles.router, vehicles.types_router, transactions.router,
          violations.router, wallets.router, cameras.router, detections.router, reports.router, analytics.router,
          users.router, notifications.router, notifications.ws_router, system.logs_router, system.settings_router):
    api_router.include_router(r)
