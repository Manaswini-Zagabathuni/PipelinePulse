"""QualityCheck and CheckResult read endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from ..enums import CheckResultStatus
from .deps import Pagination, make_page

router = APIRouter(tags=["quality"])


@router.get(
    "/quality-checks",
    response_model=schemas.Page[schemas.QualityCheckRead],
    summary="List quality checks",
)
def list_quality_checks(
    page: Pagination = Depends(),
    dataset_id: Optional[int] = Query(None, description="Filter by dataset id."),
    db: Session = Depends(get_db),
):
    return make_page(
        schemas.QualityCheckRead,
        services.list_quality_checks(db, page.limit, page.offset, dataset_id=dataset_id),
        page,
    )


@router.get(
    "/quality-checks/{check_id}",
    response_model=schemas.QualityCheckRead,
    summary="Get a quality check by id",
    responses={404: {"description": "Quality check not found"}},
)
def get_quality_check(check_id: int, db: Session = Depends(get_db)):
    obj = services.get_quality_check(db, check_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Quality check not found")
    return schemas.QualityCheckRead.model_validate(obj)


@router.get(
    "/check-results",
    response_model=schemas.Page[schemas.CheckResultRead],
    summary="List check results, newest first",
)
def list_check_results(
    page: Pagination = Depends(),
    check_id: Optional[int] = Query(None, description="Filter by quality check id."),
    run_id: Optional[int] = Query(None, description="Filter by pipeline run id."),
    result_status: Optional[CheckResultStatus] = Query(
        None, description="Filter by result status."
    ),
    db: Session = Depends(get_db),
):
    return make_page(
        schemas.CheckResultRead,
        services.list_check_results(
            db,
            page.limit,
            page.offset,
            check_id=check_id,
            run_id=run_id,
            result_status=result_status,
        ),
        page,
    )


@router.get(
    "/check-results/{result_id}",
    response_model=schemas.CheckResultRead,
    summary="Get a check result by id",
    responses={404: {"description": "Check result not found"}},
)
def get_check_result(result_id: int, db: Session = Depends(get_db)):
    obj = services.get_check_result(db, result_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Check result not found")
    return schemas.CheckResultRead.model_validate(obj)
