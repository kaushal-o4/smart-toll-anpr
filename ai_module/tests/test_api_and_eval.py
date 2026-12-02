"""API client offline behaviour + evaluation metrics."""
from ai_module.api_client import TollApiClient
from ai_module.evaluate import char_accuracy, evaluate_simulation, levenshtein


def test_offline_queue_does_not_crash():
    c = TollApiClient("http://127.0.0.1:9/api/v1", api_key="k", retries=0, timeout=0.5)
    assert c.send_event({"camera_code": "CAM-01"}) is None
    assert c.send_event({"camera_code": "CAM-01"}) is None
    assert len(c.queue) == 2
    assert c.session.headers["X-API-Key"] == "k"


def test_posts_event_with_api_key_and_flushes_queue():
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from ai_module.simulator import TrafficSimulator

    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            received.append((self.path, self.headers.get("X-API-Key"), body))
            out = json.dumps({"transaction": None, "violations": [], "plate_valid": True, "normalized_plate": "X", "message": "ok"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = TollApiClient(f"http://127.0.0.1:{srv.server_port}/api/v1", api_key="secret")
        c.queue.append({"camera_code": "CAM-09"})  # pretend an earlier event was queued offline
        ev = TrafficSimulator(seed=1, include_images=False).generate_event("CAM-01")
        res = c.send_event(ev)
        assert res["message"] == "ok"
        assert [r[0] for r in received] == ["/api/v1/detections/event"] * 2
        assert all(r[1] == "secret" for r in received)
        assert received[0][2]["camera_code"] == "CAM-09"  # backlog flushed first, in order
        assert received[1][2] == ev
        assert not c.queue and c.sent == 2
    finally:
        srv.shutdown()


def test_levenshtein_and_char_accuracy():
    assert levenshtein("MH12AB1234", "MH12AB1234") == 0
    assert levenshtein("MH12AB12O4", "MH12AB1204") == 1
    assert char_accuracy("MH12AB12O4", "MH12AB1204") == 0.9


def test_simulated_evaluation_correction_helps():
    rows = evaluate_simulation(300, seed=1)
    raw, fixed = rows["OCR text (cleaned only)"], rows["After positional correction"]
    assert fixed["exact_match_acc"] == 100.0
    assert raw["exact_match_acc"] < fixed["exact_match_acc"]
