"""Pytest fixtures: an isolated temporary SQLite DB, a TestClient and auth headers.

Environment variables are set BEFORE the app is imported so the app's engine
points at the temp DB (the real tollvision.db is never touched).
"""
import os
import random
import sys
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp(prefix="tollvision-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["SEED_HISTORY_DAYS"] = "2"          # small history = fast tests
os.environ["MEDIA_DIR"] = str(Path(_tmp, "media"))
os.environ["REPORTS_DIR"] = str(Path(_tmp, "reports"))
os.environ["AI_API_KEY"] = "test-ai-key"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import login_limiter  # noqa: E402
from app.main import app  # noqa: E402

AI_HEADERS = {"X-API-Key": "test-ai-key"}


@pytest.fixture(scope="session")
def client():
    """One app instance (startup creates + seeds the temp DB once)."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """Each test starts with a clean login rate-limit counter."""
    login_limiter.reset()
    yield


def _login(client, username, password):
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client):
    return _login(client, "admin", "Admin@123")


@pytest.fixture(scope="session")
def operator_headers(client):
    return _login(client, "operator", "Operator@123")


_used: set[str] = set()


@pytest.fixture
def make_vehicle(client, admin_headers):
    """Factory: register a fresh vehicle so each test controls its own balances."""

    def _make(fastag=1000.0, wallet=0.0, vtype_id=1, number=None):
        while number is None or number in _used:
            number = f"MH{random.randint(10, 49)}TV{random.randint(1000, 9999)}"
        _used.add(number)
        r = client.post("/api/v1/vehicles", headers=admin_headers, json={
            "vehicle_number": number, "owner_name": "Test Owner", "vehicle_type_id": vtype_id,
            "fastag_balance": fastag, "wallet_balance": wallet, "owner_phone": "+919999999999"})
        assert r.status_code == 201, r.text
        return r.json()

    return _make


def event(plate, speed=20.0, camera="CAM-03", vclass="car", conf=0.9):
    """Build a detection event body."""
    return {"camera_code": camera, "vehicle_number_raw": plate, "vehicle_class": vclass, "confidence": conf,
            "plate_confidence": 0.9, "speed_kmph": speed, "timestamp": "2026-12-02T10:00:00"}
