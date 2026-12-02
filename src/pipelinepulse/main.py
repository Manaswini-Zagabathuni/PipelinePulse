"""FastAPI application factory."""

import logging

from fastapi import FastAPI

from . import __version__
from .api import health
from .config import get_settings
from .logging_config import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json_output=settings.log_json)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Data pipeline observability, lineage, and data quality platform.",
    )
    app.include_router(health.router)

    logging.getLogger(__name__).info(
        "application configured",
        extra={"environment": settings.environment, "version": __version__},
    )
    return app


app = create_app()
