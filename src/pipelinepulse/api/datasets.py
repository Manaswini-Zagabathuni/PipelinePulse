"""Dataset read endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from .deps import Pagination, make_page

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("", response_model=schemas.Page[schemas.DatasetRead], summary="List datasets")
def list_datasets(
    page: Pagination = Depends(),
    source_id: Optional[int] = Query(None, description="Filter by data source id."),
    db: Session = Depends(get_db),
):
    """Return datasets, optionally filtered by source."""
    return make_page(
        schemas.DatasetRead,
        services.list_datasets(db, page.limit, page.offset, source_id=source_id),
        page,
    )


@router.get(
    "/{dataset_id}",
    response_model=schemas.DatasetDetail,
    summary="Get a dataset by id (with its source)",
    responses={404: {"description": "Dataset not found"}},
)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    obj = services.get_dataset(db, dataset_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return schemas.DatasetDetail.model_validate(obj)
