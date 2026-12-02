"""Health endpoints.

``/health`` is a lightweight liveness probe that never touches the database, so
it stays green even when the database is down. ``/health/ready`` is a separate
readiness probe that checks database connectivity.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import services
from ..config import get_settings
from ..db import get_db

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness probe (no database access)")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
    }


@router.get("/health/ready", summary="Readiness probe (checks the database)")
def readiness(db: Session = Depends(get_db)) -> dict:
    try:
        services.database_ready(db)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ready", "database": "ok"}
