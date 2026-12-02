"""Generic data-access helpers.

The Repository pattern keeps SQL (via the ORM) out of services and routes.
`paginate` implements the contract's search/sort/page envelope once for all
list endpoints. Sorting is only allowed on whitelisted columns, so a user
cannot inject arbitrary ORDER BY expressions.
"""
from __future__ import annotations

import math
from typing import Any, Generic, Sequence, TypeVar

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.db.base import Base

M = TypeVar("M", bound=Base)


def paginate(db: Session, stmt: Select, *, page: int, page_size: int, search: str | None = None,
             search_columns: Sequence[Any] = (), sort_by: str | None = None, sort_order: str = "desc",
             sortable: dict[str, Any] | None = None, default_sort: Any = None) -> dict[str, Any]:
    """Apply search + sort + limit/offset to `stmt` and return the paginated envelope (items are ORM rows)."""
    if search and search_columns:
        like = f"%{search.strip()}%"
        stmt = stmt.where(or_(*[col.ilike(like) for col in search_columns]))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    sortable = sortable or {}
    col = sortable.get(sort_by) if sort_by else None
    if col is None:
        col = default_sort
    if col is not None:
        stmt = stmt.order_by(col.asc() if sort_order == "asc" else col.desc())
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": list(rows), "total": total, "page": page, "page_size": page_size,
            "pages": max(1, math.ceil(total / page_size)) if page_size else 1}


class BaseRepository(Generic[M]):
    """CRUD operations shared by every entity repository."""

    model: type[M]

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, obj_id: int) -> M | None:
        """Fetch one row by primary key."""
        return self.db.get(self.model, obj_id)

    def get_by(self, **filters: Any) -> M | None:
        """Fetch the first row matching equality filters (e.g. code="CAR")."""
        return self.db.scalars(select(self.model).filter_by(**filters).limit(1)).first()

    def list_all(self) -> list[M]:
        """Return every row ordered by id (for small lookup tables)."""
        return list(self.db.scalars(select(self.model).order_by(self.model.id)).unique().all())

    def add(self, obj: M) -> M:
        """Stage a new row and flush so its id is available immediately."""
        self.db.add(obj)
        self.db.flush()
        return obj

    def delete(self, obj: M) -> None:
        """Delete a row (commit is the caller's responsibility)."""
        self.db.delete(obj)
        self.db.flush()
