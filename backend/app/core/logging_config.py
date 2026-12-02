"""Central logging setup.

One consistent format for every module's logger, so console output from the
request middleware, toll pipeline, mock SMS/email etc. is easy to follow.
"""
import logging
import sys

from app.core.config import settings


def setup_logging() -> None:
    """Configure the root logger once (idempotent)."""
    root = logging.getLogger()
    if getattr(root, "_tollvision_configured", False):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
                                           datefmt="%Y-%m-%d %H:%M:%S"))
    root.handlers = [handler]
    root.setLevel(settings.LOG_LEVEL.upper())
    root._tollvision_configured = True  # type: ignore[attr-defined]
    # SQLAlchemy is very chatty at INFO; keep it at WARNING.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Convenience wrapper so modules call get_logger(__name__)."""
    return logging.getLogger(name)
