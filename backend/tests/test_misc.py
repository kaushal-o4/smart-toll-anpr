"""Health, dashboard, analytics, reports, settings and validation smoke tests."""
import pytest


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["db"] == "ok" and body["ai_mode"] in ("simulation", "yolov8")


def test_dashboard_and_analytics(client, operator_headers):
    s = client.get("/api/v1/dashboard/stats", headers=operator_headers).json()
    assert s["total_cameras"] == 4 and s["active_cameras"] == 3
    assert len(client.get("/api/v1/dashboard/hourly-traffic", headers=operator_headers).json()) == 24
    assert len(client.get("/api/v1/analytics/heatmap", headers=operator_headers).json()) == 7 * 24
    p = client.get("/api/v1/analytics/predictions?days_ahead=5", headers=operator_headers).json()
    assert p["method"] == "linear-regression+weekday-seasonality" and len(p["revenue"]) == 5
    assert all(r["lower"] <= r["predicted"] <= r["upper"] for r in p["revenue"])


@pytest.mark.parametrize("fmt,magic", [("PDF", b"%PDF"), ("EXCEL", b"PK"), ("CSV", b"")])
def test_report_generation(client, admin_headers, fmt, magic):
    r = client.post("/api/v1/reports/generate", json={"report_type": "WEEKLY", "format": fmt}, headers=admin_headers)
    assert r.status_code == 200
    d = client.get(r.json()["download_url"], headers=admin_headers)
    assert d.status_code == 200 and d.content.startswith(magic) and len(d.content) > 50


def test_settings_validation(client, admin_headers):
    assert client.put("/api/v1/settings", json={"NOPE": 1}, headers=admin_headers).status_code == 400
    assert client.put("/api/v1/settings", json={"SPEED_LIMIT_KMPH": "abc"}, headers=admin_headers).status_code == 400
    r = client.put("/api/v1/settings", json={"PLAZA_NAME": "Test Plaza"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["PLAZA_NAME"] == "Test Plaza"


def test_vehicle_validation(client, admin_headers):
    r = client.post("/api/v1/vehicles", headers=admin_headers,
                    json={"vehicle_number": "NOTAPLATE", "owner_name": "A B", "vehicle_type_id": 1})
    assert r.status_code == 400
    r = client.post("/api/v1/vehicles", headers=admin_headers,
                    json={"vehicle_number": "MH12AB1234", "owner_name": "A B", "vehicle_type_id": 1})
    assert r.status_code == 409


def test_camera_snapshot_is_jpeg(client):
    r = client.get("/api/v1/cameras/1/snapshot")
    assert r.status_code == 200 and r.content[:2] == b"\xff\xd8"


def test_websocket_rejects_bad_token(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/notifications?token=bad") as ws:
            ws.receive_json()
