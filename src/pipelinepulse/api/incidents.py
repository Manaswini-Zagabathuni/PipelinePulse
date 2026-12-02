"""Incident read endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas, services
from ..db import get_db
from ..enums import IncidentStatus, Severity
from .deps import Pagination, make_page

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get(
    "",
    response_model=schemas.Page[schemas.IncidentRead],
    summary="List incidents, newest first",
)
def list_incidents(
    page: Pagination = Depends(),
    run_id: Optional[int] = Query(None, description="Filter by pipeline run id."),
    severity: Optional[Severity] = Query(None, description="Filter by severity."),
    status: Optional[IncidentStatus] = Query(None, description="Filter by incident status."),
    db: Session = Depends(get_db),
):
    return make_page(
        schemas.IncidentRead,
        services.list_incidents(
            db, page.limit, page.offset, run_id=run_id, severity=severity, status=status
        ),
        page,
    )


@router.get(
    "/{incident_id}",
    response_model=schemas.IncidentRead,
    summary="Get an incident by id",
    responses={404: {"description": "Incident not found"}},
)
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    obj = services.get_incident(db, incident_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return schemas.IncidentRead.model_validate(obj)
