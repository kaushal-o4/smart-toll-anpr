"""Helpers for saving evidence images under backend/media and building their URLs."""
from __future__ import annotations

import base64
import binascii
import uuid
from datetime import datetime
from pathlib import Path

from app.core.config import settings

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # refuse absurdly large uploads


def media_url(relative_path: str | None) -> str | None:
    """Turn a stored relative path ("plates/x.jpg") into a URL ("/media/plates/x.jpg")."""
    if not relative_path:
        return None
    if relative_path.startswith(("http://", "https://", "/media/")):
        return relative_path
    return "/media/" + relative_path.replace("\\", "/").lstrip("/")


def save_bytes(data: bytes, folder: str, ext: str = "jpg") -> str:
    """Write bytes to media/<folder>/<date>/<uuid>.<ext>; return the relative path."""
    day = datetime.now().strftime("%Y%m%d")
    rel = Path(folder) / day / f"{uuid.uuid4().hex[:16]}.{ext}"
    full = Path(settings.MEDIA_DIR) / rel
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_bytes(data)
    return rel.as_posix()


def save_b64_image(b64: str | None, folder: str) -> str | None:
    """Decode a (data-URL or raw) base64 image and save it. Invalid input is ignored safely."""
    if not b64:
        return None
    if "," in b64[:100] and b64.startswith("data:"):
        b64 = b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(b64, validate=False)
    except (binascii.Error, ValueError):
        return None
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        return None
    ext = "png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "jpg"
    return save_bytes(raw, folder, ext)
