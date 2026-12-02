"""DataSource read endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from .deps import Pagination, make_page

router = APIRouter(prefix="/data-sources", tags=["data-sources"])


@router.get("", response_model=schemas.Page[schemas.DataSourceRead], summary="List data sources")
def list_data_sources(page: Pagination = Depends(), db: Session = Depends(get_db)):
    """Return the external data sources that provide datasets, paginated."""
    return make_page(
        schemas.DataSourceRead, services.list_data_sources(db, page.limit, page.offset), page
    )


@router.get(
    "/{source_id}",
    response_model=schemas.DataSourceRead,
    summary="Get a data source by id",
    responses={404: {"description": "Data source not found"}},
)
def get_data_source(source_id: int, db: Session = Depends(get_db)):
    obj = services.get_data_source(db, source_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Data source not found")
    return schemas.DataSourceRead.model_validate(obj)
