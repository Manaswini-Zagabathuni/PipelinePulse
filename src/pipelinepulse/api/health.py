"""Health/liveness endpoint.

Deliberately does not touch the database so it works as a liveness probe even
when the database is unavailable. A database readiness check can be added in a
later phase.
"""

from fastapi import APIRouter

from ..config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
    }
