"""Shared Pydantic schemas: pagination envelope, simple messages, ORM base config."""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    """Base for response models built directly from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    """Paginated response: {items, total, page, page_size, pages} (CONTRACT.md)."""

    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class Message(BaseModel):
    """Generic `{message}` response for actions without a body."""

    message: str


class CountOut(BaseModel):
    count: int


class PageParams(BaseModel):
    """Validated pagination/sorting query parameters shared by every list endpoint."""

    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    search: str | None = Field(None, max_length=100)
    sort_by: str | None = Field(None, max_length=40)
    sort_order: str = Field("desc", pattern="^(asc|desc)$")
