"""End-to-end toll pipeline: deduction, overspeed fine, pending, blacklist, duplicates."""
from tests.conftest import AI_HEADERS, event


def post_event(client, body):
    r = client.post("/api/v1/detections/event", json=body, headers=AI_HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


def test_detection_deducts_toll_from_fastag(client, admin_headers, make_vehicle):
    v = make_vehicle(fastag=1000)
    res = post_event(client, event(v["vehicle_number"], speed=20))
    t = res["transaction"]
    assert res["plate_valid"] is True and res["violations"] == []
    # CAR: 65 toll + 18% GST (11.70) = 76.70
    assert (t["toll_amount"], t["tax_amount"], t["fine_amount"], t["total_amount"]) == (65.0, 11.7, 0.0, 76.7)
    assert t["status"] == "SUCCESS" and t["payment_method"] == "FASTAG"
    assert t["txn_id"].startswith("TXN") and t["camera"]["code"] == "CAM-03"
    after = client.get(f"/api/v1/vehicles/{v['id']}", headers=admin_headers).json()
    assert after["fastag_balance"] == 923.3 == t["balance_after"]


def test_ocr_noise_is_corrected(client, make_vehicle):
    make_vehicle(fastag=500, number="MH12TV4580")
    res = post_event(client, event("mh-12 tv 458O", speed=10))
    assert res["normalized_plate"] == "MH12TV4580"
    assert res["transaction"]["owner_name"] == "Test Owner"


def test_overspeed_creates_fine(client, make_vehicle):
    v = make_vehicle(fastag=5000)
    res = post_event(client, event(v["vehicle_number"], speed=42))
    over = [x for x in res["violations"] if x["type"] == "OVERSPEED"]
    assert len(over) == 1
    # 500 + 100 * (42 - 30) = 1700
    assert over[0]["fine_amount"] == 1700.0 and over[0]["speed_limit"] == 30.0 and over[0]["severity"] == "MEDIUM"
    t = res["transaction"]
    assert t["fine_amount"] == 1700.0 and t["total_amount"] == 1776.7 and t["status"] == "SUCCESS"
    assert over[0]["status"] == "PAID"  # collected together with the toll


def test_fine_is_capped(client, make_vehicle):
    v = make_vehicle(fastag=10000)
    res = post_event(client, event(v["vehicle_number"], speed=120))
    assert [x["fine_amount"] for x in res["violations"] if x["type"] == "OVERSPEED"] == [5000.0]


def test_wallet_used_when_fastag_insufficient(client, make_vehicle):
    v = make_vehicle(fastag=10, wallet=500)
    t = post_event(client, event(v["vehicle_number"]))["transaction"]
    assert t["status"] == "SUCCESS" and t["payment_method"] == "WALLET" and t["balance_after"] == 423.3


def test_insufficient_balance_is_pending(client, admin_headers, make_vehicle):
    v = make_vehicle(fastag=10, wallet=5)
    t = post_event(client, event(v["vehicle_number"]))["transaction"]
    assert t["status"] == "PENDING" and t["payment_method"] == "PENDING"
    after = client.get(f"/api/v1/vehicles/{v['id']}", headers=admin_headers).json()
    assert after["fastag_balance"] == 10.0 and after["wallet_balance"] == 5.0   # untouched
    notes = client.get("/api/v1/notifications?search=Insufficient", headers=admin_headers).json()
    assert notes["total"] >= 1
    r = client.post(f"/api/v1/transactions/{t['id']}/settle", json={"payment_method": "CASH"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["status"] == "SUCCESS" and r.json()["payment_method"] == "CASH"


def test_unregistered_vehicle_is_pending_unknown(client):
    t = post_event(client, event("RJ14ZQ7311"))["transaction"]
    assert t["owner_name"] == "UNKNOWN" and t["status"] == "PENDING"


def test_blacklisted_vehicle_alert(client, admin_headers, make_vehicle):
    v = make_vehicle(fastag=1000)
    r = client.post(f"/api/v1/vehicles/{v['id']}/blacklist", json={"is_blacklisted": True, "reason": "test"},
                    headers=admin_headers)
    assert r.status_code == 200 and r.json()["is_blacklisted"] is True
    res = post_event(client, event(v["vehicle_number"]))
    bl = [x for x in res["violations"] if x["type"] == "BLACKLISTED"]
    assert len(bl) == 1 and bl[0]["severity"] == "HIGH"
    alerts = client.get("/api/v1/dashboard/alerts?limit=10", headers=admin_headers).json()
    assert any(a["type"] == "ALERT" and a["severity"] == "HIGH" and v["vehicle_number"] in a["message"]
               for a in alerts)


def test_seeded_stolen_vehicle(client):
    res = post_event(client, event("UP16XY4545", vclass="suv"))
    assert any(x["type"] == "STOLEN" and x["severity"] == "HIGH" for x in res["violations"])


def test_duplicate_plate_at_two_cameras(client, make_vehicle):
    v = make_vehicle(fastag=2000)
    post_event(client, event(v["vehicle_number"], camera="CAM-01"))
    res = post_event(client, event(v["vehicle_number"], camera="CAM-02"))
    assert any(x["type"] == "DUPLICATE_PLATE" for x in res["violations"])


def test_type_mismatch_flags_clone(client, make_vehicle):
    v = make_vehicle(fastag=2000)  # registered as CAR
    res = post_event(client, event(v["vehicle_number"], vclass="truck"))
    assert any(x["type"] == "DUPLICATE_PLATE" for x in res["violations"])


def test_invalid_plate_creates_no_transaction(client):
    res = post_event(client, event("HELLO"))
    assert res["plate_valid"] is False and res["transaction"] is None


def test_unknown_camera_404(client):
    r = client.post("/api/v1/detections/event", json=event("MH12AB1234", camera="CAM-99"), headers=AI_HEADERS)
    assert r.status_code == 404


def test_simulate_and_live_feed(client, operator_headers):
    r = client.post("/api/v1/detections/simulate", json={"count": 3}, headers=operator_headers)
    assert r.status_code == 200 and r.json()["count"] == 3
    live = client.get("/api/v1/detections/live?limit=5", headers=operator_headers).json()
    assert len(live) >= 3


def test_receipt_has_qr(client, admin_headers, make_vehicle):
    v = make_vehicle(fastag=300)
    t = post_event(client, event(v["vehicle_number"]))["transaction"]
    rc = client.get(f"/api/v1/transactions/{t['id']}/receipt", headers=admin_headers).json()
    assert rc["qr_code"].startswith("TOLLVISION|" + t["txn_id"]) and rc["qr_code_image"].startswith("data:image/png")
    pdf = client.get(f"/api/v1/transactions/{t['id']}/receipt.pdf", headers=admin_headers)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
