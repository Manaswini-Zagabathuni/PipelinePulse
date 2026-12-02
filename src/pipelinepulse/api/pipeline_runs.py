"""PipelineRun read endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from ..enums import RunStatus
from .deps import Pagination, make_page

router = APIRouter(prefix="/pipeline-runs", tags=["pipeline-runs"])


@router.get(
    "",
    response_model=schemas.Page[schemas.PipelineRunRead],
    summary="List pipeline runs, newest first",
)
def list_pipeline_runs(
    page: Pagination = Depends(),
    pipeline_id: Optional[int] = Query(None, description="Filter by pipeline id."),
    run_status: Optional[RunStatus] = Query(None, description="Filter by run status."),
    db: Session = Depends(get_db),
):
    return make_page(
        schemas.PipelineRunRead,
        services.list_pipeline_runs(
            db, page.limit, page.offset, pipeline_id=pipeline_id, run_status=run_status
        ),
        page,
    )


@router.get(
    "/{run_id}",
    response_model=schemas.PipelineRunRead,
    summary="Get a pipeline run by id",
    responses={404: {"description": "Pipeline run not found"}},
)
def get_pipeline_run(run_id: int, db: Session = Depends(get_db)):
    obj = services.get_pipeline_run(db, run_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Pipeline run not found")
    return schemas.PipelineRunRead.model_validate(obj)
