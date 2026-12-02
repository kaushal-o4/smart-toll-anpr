"""Role-based access control."""
from tests.conftest import event


def test_no_token_is_401(client):
    assert client.get("/api/v1/vehicles").status_code == 401


def test_bad_token_is_401(client):
    assert client.get("/api/v1/vehicles", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_operator_can_read_vehicles(client, operator_headers):
    r = client.get("/api/v1/vehicles?page_size=5", headers=operator_headers)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"items", "total", "page", "page_size", "pages"} and len(body["items"]) == 5


def test_operator_cannot_write_vehicles(client, operator_headers):
    r = client.post("/api/v1/vehicles", headers=operator_headers,
                    json={"vehicle_number": "MH12ZZ1111", "owner_name": "X Y", "vehicle_type_id": 1})
    assert r.status_code == 403


def test_operator_cannot_manage_users_logs_settings(client, operator_headers):
    assert client.get("/api/v1/users", headers=operator_headers).status_code == 403
    assert client.get("/api/v1/logs", headers=operator_headers).status_code == 403
    assert client.put("/api/v1/settings", headers=operator_headers, json={"SPEED_LIMIT_KMPH": 40}).status_code == 403


def test_admin_can_manage_users(client, admin_headers):
    assert client.get("/api/v1/users", headers=admin_headers).status_code == 200


def test_admin_cannot_delete_self(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    assert client.delete(f"/api/v1/users/{me['id']}", headers=admin_headers).status_code == 400


def test_detection_event_requires_key_or_admin(client, operator_headers):
    body = event("MH12AB1234")
    assert client.post("/api/v1/detections/event", json=body).status_code == 401
    assert client.post("/api/v1/detections/event", json=body, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/api/v1/detections/event", json=body, headers=operator_headers).status_code == 403
