"""Command-line entry point for the camera-side ANPR agent.

Usage::

    python -m ai_module.run --source sim --camera CAM-01 --api http://localhost:8000/api/v1 --interval 3
    python -m ai_module.run --source webcam --camera CAM-02 --show
    python -m ai_module.run --source traffic.mp4 --camera CAM-03 --show --mode yolov8

* ``--source sim``    : simulation - one synthetic event every ``--interval`` seconds
                        (and synthetic frames if ``--show``).
* ``--source webcam`` : camera index 0 (or ``--source 1`` for another index).
* ``--source <path>`` : a video file, processed with the full pipeline.

If the heavy AI libs are missing, video/webcam sources fall back to simulation.
Stop with Ctrl+C (or ``q`` in the window); ``--duration`` stops automatically.
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import time
from typing import List, Optional

from .api_client import TollApiClient
from .config import AIConfig
from .pipeline import ANPRPipeline
from .plate_validator import validate_plate

log = logging.getLogger("ai_module.run")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m ai_module.run", description="TollVision ANPR camera agent")
    p.add_argument("--source", default="sim", help="sim | webcam | <camera index> | <video file path>")
    p.add_argument("--camera", default="CAM-01", help="camera code registered in the backend (e.g. CAM-01)")
    p.add_argument("--api", default=os.environ.get("TOLLVISION_API", "http://localhost:8000/api/v1"), help="backend API base URL")
    p.add_argument("--api-key", default=None, help="X-API-Key (default: env AI_API_KEY or tollvision-dev-ai-key)")
    p.add_argument("--interval", type=float, default=3.0, help="seconds between simulated events (sim mode)")
    p.add_argument("--mode", default="auto", choices=("auto", "yolov8", "simulation"), help="pipeline mode")
    p.add_argument("--show", action="store_true", help="show annotated frames in an OpenCV window")
    p.add_argument("--duration", type=float, default=0, help="stop after N seconds (0 = run forever)")
    p.add_argument("--max-events", type=int, default=0, help="stop after N events (0 = unlimited)")
    p.add_argument("--known-plates", default=None, help="comma-separated plates or a .txt file (one per line) to favour in simulation")
    p.add_argument("--no-send", action="store_true", help="do not POST to the backend (print events only)")
    p.add_argument("--seed", type=int, default=None, help="random seed for reproducible simulation")
    p.add_argument("--speed-limit", type=float, default=None, help="override speed limit (km/h)")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def _load_known_plates(spec: Optional[str]) -> Optional[List[str]]:
    if not spec:
        return None
    if os.path.isfile(spec):
        with open(spec, encoding="utf-8") as fh:
            return [ln.strip() for ln in fh if ln.strip()]
    return [s.strip() for s in spec.split(",") if s.strip()]


def _summary(ev: dict) -> str:
    v = validate_plate(ev["vehicle_number_raw"])
    sp = ev.get("speed_kmph")
    return f"{ev['camera_code']} {ev['vehicle_class']:<13} raw={ev['vehicle_number_raw']!r:<16} -> {v['normalized']:<11} {'valid' if v['is_valid'] else 'INVALID':<7} speed={sp if sp is not None else '-'} km/h"


def _handle_result(res, ev: dict) -> None:
    if res is None:
        return
    if res.get("error"):
        log.error("event rejected: %s", res.get("detail"))
        return
    txn = res.get("transaction") or {}
    vios = res.get("violations") or []
    log.info("backend: %s txn=%s status=%s total=%s violations=%s", res.get("message", "ok"), txn.get("txn_id"), txn.get("status"), txn.get("total_amount"), [v.get("type") for v in vios])


def _show(window: str, frame) -> bool:
    """Display a frame; return False if the user pressed q / closed the window."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return True
    if isinstance(frame, (bytes, bytearray)):
        frame = cv2.imdecode(np.frombuffer(frame, dtype="uint8"), cv2.IMREAD_COLOR)
    try:
        cv2.imshow(window, frame)
        return (cv2.waitKey(1) & 0xFF) != ord("q")
    except cv2.error:  # headless OpenCV build
        log.warning("--show unavailable (opencv-python-headless installed?)")
        return True


def run_simulation(args, pipeline: ANPRPipeline, client: Optional[TollApiClient], stop) -> int:
    """Emit a simulated event every ``--interval`` seconds."""
    known = _load_known_plates(args.known_plates)
    sent = 0
    next_event = time.time()
    while not stop():
        now = time.time()
        if now >= next_event:
            ev = pipeline.simulate_event(args.camera, known_plates=known)
            log.info("EVENT %s", _summary(ev))
            if client:
                _handle_result(client.send_event(ev), ev)
            sent += 1
            next_event = now + args.interval
            if args.max_events and sent >= args.max_events:
                break
        if args.show:
            if not _show(f"TollVision {args.camera} (simulation)", pipeline.simulator.render_frame(args.camera, speed_limit=pipeline.config.speed_limit_kmph)):
                break
            time.sleep(0.03)
        else:
            time.sleep(min(0.2, max(0.0, next_event - time.time())))
    return sent


def run_video(args, pipeline: ANPRPipeline, client: Optional[TollApiClient], stop) -> int:
    """Read frames from webcam / video and run the full pipeline."""
    import cv2

    src = args.source
    cap_src = 0 if src == "webcam" else (int(src) if src.isdigit() else src)
    cap = cv2.VideoCapture(cap_src)
    if not cap.isOpened():
        log.error("Could not open video source %r", src)
        return 0
    is_file = not isinstance(cap_src, int)
    video_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frame_idx, sent, t0 = 0, 0, time.time()
    try:
        while not stop():
            ok, frame = cap.read()
            if not ok:
                log.info("End of video")
                break
            # for files use the video clock (correct speed even if processing is slow)
            ts = t0 + frame_idx / video_fps if is_file else time.time()
            frame_idx += 1
            annotated, events = pipeline.process_frame(frame, args.camera, ts)
            for ev in events:
                log.info("EVENT %s", _summary(ev))
                if client:
                    _handle_result(client.send_event(ev), ev)
                sent += 1
            if args.show and not _show(f"TollVision {args.camera}", annotated):
                break
            if args.max_events and sent >= args.max_events:
                break
    finally:
        cap.release()
        if args.show:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass
    return sent


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    config = AIConfig(api_url=args.api)
    if args.speed_limit:
        config.speed_limit_kmph = args.speed_limit
    mode = "simulation" if args.source == "sim" else args.mode
    if mode == "auto" or mode == "yolov8":
        try:
            pipeline = ANPRPipeline(mode=mode, config=config, seed=args.seed)
        except RuntimeError as exc:
            log.warning("%s - falling back to simulation", exc)
            pipeline = ANPRPipeline(mode="simulation", config=config, seed=args.seed)
    else:
        pipeline = ANPRPipeline(mode="simulation", config=config, seed=args.seed)

    client = None if args.no_send else TollApiClient(args.api, args.api_key, queue_file=os.environ.get("AI_QUEUE_FILE"))
    log.info("TollVision AI agent | camera=%s source=%s mode=%s api=%s", args.camera, args.source, pipeline.mode, args.api if client else "(disabled)")
    if client and client.health() is None:
        log.warning("Backend not reachable at %s - events will be queued until it comes up", args.api)

    stopped = {"flag": False}
    deadline = time.time() + args.duration if args.duration else None

    def _sigint(*_):
        stopped["flag"] = True

    signal.signal(signal.SIGINT, _sigint)

    def stop() -> bool:
        return stopped["flag"] or (deadline is not None and time.time() >= deadline)

    if pipeline.mode == "simulation":
        n = run_simulation(args, pipeline, client, stop)
    else:
        n = run_video(args, pipeline, client, stop)
    if client:
        client.flush_queue()
        log.info("Done: %d events generated, %d delivered, %d still queued", n, client.sent, len(client.queue))
    else:
        log.info("Done: %d events generated", n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
