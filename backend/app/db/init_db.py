"""Create tables and seed demo data at application startup."""
from __future__ import annotations

import logging

from sqlalchemy import func, select

from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401  (registers all tables on Base.metadata)
from app.models import Transaction, User

logger = logging.getLogger("tollvision.db")


def init_db(seed: bool | None = None) -> None:
    """create_all() is idempotent; seeding runs only when users or history are missing."""
    Base.metadata.create_all(bind=engine)
    if not (settings.SEED_ON_STARTUP if seed is None else seed):
        return
    from app.db.seeder import seed_all
    with SessionLocal() as db:
        has_users = db.scalar(select(func.count(User.id))) or 0
        has_txns = db.scalar(select(func.count(Transaction.id))) or 0
        if not has_users or not has_txns:
            logger.info("Seeding database (users=%s, transactions=%s)...", has_users, has_txns)
            seed_all(db)
