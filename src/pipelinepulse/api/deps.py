"""Shared API dependencies and helpers."""

from __future__ import annotations

from typing import Any

from fastapi import Query
from pydantic import BaseModel

from .. import schemas


class Pagination:
    """Simple validated limit/offset pagination, shared by list endpoints."""

    def __init__(
        self,
        limit: int = Query(50, ge=1, le=100, description="Maximum number of items to return."),
        offset: int = Query(0, ge=0, description="Number of items to skip."),
    ) -> None:
        self.limit = limit
        self.offset = offset


def make_page(
    schema: type[BaseModel],
    result: tuple[list[Any], int],
    pagination: Pagination,
) -> schemas.Page:
    """Build a Page response from a (items, total) service result."""
    items, total = result
    return schemas.Page(
        items=[schema.model_validate(obj) for obj in items],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )
