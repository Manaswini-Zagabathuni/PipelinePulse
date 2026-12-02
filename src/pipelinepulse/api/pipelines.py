"""Pipeline read endpoints (including steps and runs sub-resources)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from ..enums import RunStatus
from .deps import Pagination, make_page

router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.get("", response_model=schemas.Page[schemas.PipelineRead], summary="List pipelines")
def list_pipelines(page: Pagination = Depends(), db: Session = Depends(get_db)):
    return make_page(
        schemas.PipelineRead, services.list_pipelines(db, page.limit, page.offset), page
    )


@router.get(
    "/{pipeline_id}",
    response_model=schemas.PipelineDetail,
    summary="Get a pipeline with its ordered steps and dataset associations",
    responses={404: {"description": "Pipeline not found"}},
)
def get_pipeline(pipeline_id: int, db: Session = Depends(get_db)):
    obj = services.get_pipeline(db, pipeline_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    base = schemas.PipelineRead.model_validate(obj).model_dump()
    links = services.get_pipeline_dataset_links(db, pipeline_id)
    return schemas.PipelineDetail(
        **base,
        steps=[schemas.PipelineStepRead.model_validate(s) for s in obj.steps],
        datasets=[
            schemas.PipelineDatasetLink(dataset_id=r.dataset_id, name=r.name, data_role=r.data_role)
            for r in links
        ],
    )


@router.get(
    "/{pipeline_id}/steps",
    response_model=list[schemas.PipelineStepRead],
    summary="List a pipeline's steps, ordered by step_order",
    responses={404: {"description": "Pipeline not found"}},
)
def list_pipeline_steps(pipeline_id: int, db: Session = Depends(get_db)):
    if not services.pipeline_exists(db, pipeline_id):
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return [
        schemas.PipelineStepRead.model_validate(s)
        for s in services.list_pipeline_steps(db, pipeline_id)
    ]


@router.get(
    "/{pipeline_id}/runs",
    response_model=schemas.Page[schemas.PipelineRunRead],
    summary="List a pipeline's runs, newest first",
    responses={404: {"description": "Pipeline not found"}},
)
def list_pipeline_runs(
    pipeline_id: int,
    page: Pagination = Depends(),
    run_status: Optional[RunStatus] = Query(None, description="Filter by run status."),
    db: Session = Depends(get_db),
):
    if not services.pipeline_exists(db, pipeline_id):
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return make_page(
        schemas.PipelineRunRead,
        services.list_pipeline_runs(
            db, page.limit, page.offset, pipeline_id=pipeline_id, run_status=run_status
        ),
        page,
    )
