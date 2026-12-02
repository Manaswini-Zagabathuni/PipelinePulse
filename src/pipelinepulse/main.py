"""FastAPI application factory."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from . import __version__
from .api import (
    data_sources,
    datasets,
    health,
    incidents,
    pipeline_runs,
    pipelines,
    quality,
)
from .config import get_settings
from .logging_config import configure_logging

logger = logging.getLogger(__name__)

API_V1 = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json_output=settings.log_json)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Read-only API over PipelinePulse metadata: data sources, datasets, "
            "pipelines and their steps, pipeline runs, quality checks and results, "
            "and incidents."
        ),
    )

    # Health endpoints live at the root; resource routers are versioned.
    app.include_router(health.router)
    for module in (data_sources, datasets, pipelines, pipeline_runs, quality, incidents):
        app.include_router(module.router, prefix=API_V1)

    @app.exception_handler(SQLAlchemyError)
    async def _database_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        # Log the detail server-side; never leak database internals to the client.
        logger.exception("unhandled database error")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    logger.info(
        "application configured",
        extra={"environment": settings.environment, "version": __version__},
    )
    return app


app = create_app()
