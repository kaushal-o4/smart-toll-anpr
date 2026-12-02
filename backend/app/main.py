"""FastAPI application factory and entry point (`uvicorn app.main:app`).

Wires together: logging, CORS, request-logging middleware, security headers,
exception handlers, static /media files, the v1 API router, /health and the
startup lifespan (create tables + seed + bind the WebSocket event loop).
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import setup_logging
from app.db.init_db import init_db
from app.schemas.misc import HealthOut
from app.services import ai_bridge
from app.services.realtime import manager

setup_logging()
logger = logging.getLogger("tollvision")

TAGS = [
    {"name": "Auth", "description": "JWT login, refresh, logout and password reset."},
    {"name": "Dashboard", "description": "KPIs and charts for the home dashboard."},
    {"name": "Vehicles", "description": "Registered vehicles, blacklist/stolen flags, toll tariffs."},
    {"name": "Transactions", "description": "Toll transactions, receipts (JSON/PDF+QR), settlement."},
    {"name": "Violations", "description": "Overspeed / cloned plate / blacklist violations and fines."},
    {"name": "Wallet", "description": "FASTag and wallet balances, recharge and ledger."},
    {"name": "Cameras", "description": "ANPR cameras, heartbeat, snapshot and MJPEG live stream."},
    {"name": "Detections (AI)", "description": "AI ingestion -> full toll pipeline; simulation for demos."},
    {"name": "Reports", "description": "PDF / Excel / CSV report generation."},
    {"name": "Analytics", "description": "Aggregations, heatmap and forecasting."},
    {"name": "Users", "description": "Staff accounts and role permissions (admin)."},
    {"name": "Notifications", "description": "In-app alerts + WebSocket real-time push."},
    {"name": "Logs", "description": "Audit trail of every mutating action (admin)."},
    {"name": "Settings", "description": "Runtime business rules (speed limit, GST, fines)."},
    {"name": "System", "description": "Health check."},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Startup: create tables + seed (in a thread), bind WS loop, warm up the AI bridge."""
    Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.REPORTS_DIR).mkdir(parents=True, exist_ok=True)
    manager.bind_loop(asyncio.get_running_loop())
    await asyncio.to_thread(init_db)
    logger.info("TollVision API ready - DB=%s, AI mode=%s", settings.DATABASE_URL.split("@")[-1],
                await asyncio.to_thread(ai_bridge.ai_mode))
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title="TollVision API - Smart Barrier-Free Toll & Speed Enforcement",
        description="Backend for the AI-based barrier-free toll collection and speed enforcement system using "
                    "ANPR. Authenticate via **POST /api/v1/auth/login**, then click *Authorize* and paste the "
                    "`access_token`. Default users: `admin / Admin@123`, `operator / Operator@123`.",
        version=settings.APP_VERSION, openapi_tags=TAGS, lifespan=lifespan,
        docs_url="/docs", redoc_url="/redoc", openapi_url="/openapi.json",
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition"])

    access_log = logging.getLogger("tollvision.http")

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        """Log method, path, status and latency of every request; add security headers + request id."""
        rid = uuid.uuid4().hex[:8]
        start = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        if not request.url.path.endswith("/stream"):
            access_log.info("%s %s %s -> %s (%.1f ms)", rid, request.method, request.url.path,
                            response.status_code, ms)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    register_exception_handlers(app)
    app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR, check_dir=False), name="media")
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", response_model=HealthOut, tags=["System"], summary="Liveness + DB + AI mode")
    def health(db: Session = Depends(get_db)):
        try:
            db.execute(select(1))
            db_status = "ok"
        except Exception:  # noqa: BLE001
            db_status = "error"
        return {"status": "ok" if db_status == "ok" else "degraded", "db": db_status,
                "ai_mode": ai_bridge.ai_mode(), "version": settings.APP_VERSION}

    app.add_api_route("/api/v1/health", health, methods=["GET"], response_model=HealthOut, tags=["System"],
                      summary="Health (same as /health, under the API prefix)")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")

    return app


Path(settings.MEDIA_DIR).mkdir(parents=True, exist_ok=True)
app = create_app()
