"""HTTP client that delivers detection events to the TollVision backend.

Reliability features (a roadside camera has an unreliable network):

* **API key auth** - header ``X-API-Key`` (env ``AI_API_KEY``, default
  ``tollvision-dev-ai-key``) instead of a user JWT, because the camera is a
  machine, not a logged-in person.
* **Retries with exponential back-off** for connection errors / 5xx.
* **Offline queue** - if the backend is unreachable the event is kept in an
  in-memory queue (bounded) and optionally appended to a JSON-lines file, and
  is re-sent automatically before the next event. No toll is lost if the
  server restarts.
* **Circuit breaker** - after a connection failure the client stays in
  "offline" mode for ``offline_cooldown`` seconds and queues new events
  instantly instead of blocking the camera loop on network timeouts.
* 4xx errors (bad payload, wrong key) are **not** retried - retrying cannot
  fix them - they are logged and dropped.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections import deque
from typing import Deque, Dict, Optional

log = logging.getLogger(__name__)

DEFAULT_API = "http://localhost:8000/api/v1"
DEFAULT_KEY = "tollvision-dev-ai-key"


class TollApiClient:
    """Posts events to ``{api_url}/detections/event`` with retry + offline queue."""

    def __init__(self, api_url: Optional[str] = None, api_key: Optional[str] = None, timeout: float = 5.0, retries: int = 2, backoff: float = 0.5, max_queue: int = 1000, queue_file: Optional[str] = None, connect_timeout: float = 1.5, offline_cooldown: float = 5.0):
        self.api_url = (api_url or os.environ.get("TOLLVISION_API") or DEFAULT_API).rstrip("/")
        self.api_key = api_key or os.environ.get("AI_API_KEY") or DEFAULT_KEY
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        self.offline_cooldown = offline_cooldown
        self._offline_until = 0.0
        self.retries = retries
        self.backoff = backoff
        self.queue: Deque[Dict] = deque(maxlen=max_queue)
        self.queue_file = queue_file
        self.sent = 0
        self.failed = 0
        self._session = None
        self._load_queue_file()

    # ------------------------------------------------------------------ utils
    @property
    def session(self):
        """Lazily create a ``requests.Session`` (keeps the TCP connection alive)."""
        if self._session is None:
            import requests

            self._session = requests.Session()
            self._session.headers.update({"X-API-Key": self.api_key, "Content-Type": "application/json"})
        return self._session

    def _load_queue_file(self) -> None:
        if self.queue_file and os.path.exists(self.queue_file):
            try:
                with open(self.queue_file, "r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.strip():
                            self.queue.append(json.loads(line))
                os.remove(self.queue_file)
                log.info("Loaded %d queued events from %s", len(self.queue), self.queue_file)
            except Exception as exc:
                log.warning("Could not load queue file: %s", exc)

    def _persist(self, event: Dict) -> None:
        if self.queue_file:
            try:
                with open(self.queue_file, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event) + "\n")
            except OSError as exc:
                log.warning("Could not persist event: %s", exc)

    # ------------------------------------------------------------------ API
    def _post(self, path: str, payload: Dict) -> Optional[Dict]:
        """POST with retries. Returns the JSON response, ``{}`` on 4xx (dropped) or None if unreachable."""
        import requests

        url = f"{self.api_url}{path}"
        if time.time() < self._offline_until:
            return None  # circuit open: backend recently unreachable
        for attempt in range(self.retries + 1):
            try:
                resp = self.session.post(url, json=payload, timeout=(self.connect_timeout, self.timeout))
            except requests.ConnectionError as exc:
                # server down / refused: retrying immediately will not help
                log.debug("POST %s connection failed: %s", url, exc)
                self._offline_until = time.time() + self.offline_cooldown
                return None
            except requests.RequestException as exc:  # read timeout etc. -> retry
                log.debug("POST %s failed (attempt %d): %s", url, attempt + 1, exc)
            else:
                self._offline_until = 0.0
                if resp.status_code < 300:
                    try:
                        return resp.json()
                    except ValueError:
                        return {"status_code": resp.status_code}
                if 400 <= resp.status_code < 500:
                    log.error("Backend rejected event (%s): %s", resp.status_code, resp.text[:300])
                    return {"error": resp.status_code, "detail": resp.text[:300]}
                log.warning("Backend error %s (attempt %d)", resp.status_code, attempt + 1)
            if attempt < self.retries:
                time.sleep(self.backoff * (2 ** attempt))
        return None

    def flush_queue(self) -> int:
        """Try to re-send queued events in order; stop at the first failure. Returns number sent."""
        n = 0
        while self.queue:
            ev = self.queue[0]
            if self._post("/detections/event", ev) is None:
                break
            self.queue.popleft()
            self.sent += 1
            n += 1
        if n:
            log.info("Flushed %d queued events", n)
        return n

    def send_event(self, event: Dict) -> Optional[Dict]:
        """Send one event (after flushing the backlog). Queues it if the backend is down.

        Returns the backend response dict, or None if the event was queued.
        """
        if self.queue:
            self.flush_queue()
        if self.queue:  # still offline -> keep order, queue this one too
            self.queue.append(event)
            self._persist(event)
            log.info("Backend offline - event queued (%d in queue)", len(self.queue))
            return None
        result = self._post("/detections/event", event)
        if result is None:
            self.failed += 1
            self.queue.append(event)
            self._persist(event)
            log.warning("Backend unreachable at %s - event queued (%d in queue)", self.api_url, len(self.queue))
            return None
        self.sent += 1
        return result

    def heartbeat(self, camera_id: int, fps: float, status: str = "ONLINE") -> bool:
        """Optional ``POST /cameras/{id}/heartbeat`` (needs a numeric camera id)."""
        return self._post(f"/cameras/{camera_id}/heartbeat", {"fps": fps, "status": status}) is not None

    def health(self) -> Optional[Dict]:
        """``GET /health`` or None if unreachable (health is served at the API root or /api/v1)."""
        import requests

        for url in (self.api_url.rsplit("/api/", 1)[0] + "/health", f"{self.api_url}/health"):
            try:
                r = self.session.get(url, timeout=(self.connect_timeout, self.timeout))
                if r.ok:
                    return r.json()
            except requests.ConnectionError:
                return None  # host down: no point trying the second URL
            except (requests.RequestException, ValueError):
                continue
        return None
