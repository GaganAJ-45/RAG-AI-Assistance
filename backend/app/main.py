"""FastAPI application entry point for Knowledge Assistant."""

import logging

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from .api.routes.auth import router as auth_router
from .api.routes.health import router as health_router
from .core.config import (
    FRONTEND_ASSETS,
    FRONTEND_INDEX,
    ConfigurationError,
    settings,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.application_name,
    description=settings.application_description,
    version="0.1.0",
)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS), name="frontend-assets")


@app.exception_handler(ConfigurationError)
async def configuration_error_handler(_, exc: ConfigurationError) -> JSONResponse:
    """Return a safe, actionable response when runtime configuration is missing."""

    logger.error("Required application configuration is missing: %s", exc)
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_, exc: SQLAlchemyError) -> JSONResponse:
    """Hide database internals while logging a diagnostic server-side."""

    logger.exception("Database operation failed", exc_info=exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is temporarily unavailable."},
    )


@app.get("/", include_in_schema=False)
async def serve_frontend() -> FileResponse:
    """Serve the frontend shell from an absolute project path."""

    return FileResponse(FRONTEND_INDEX)
