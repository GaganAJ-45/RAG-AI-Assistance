"""FastAPI application entry point for Knowledge Assistant."""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware

from .api.routes.activity import router as activity_router
from .api.routes.auth import router as auth_router
from .api.routes.chat import router as chat_router
from .api.routes.conversations import router as conversations_router
from .api.routes.document_indexing import router as document_indexing_router
from .api.routes.document_processing import router as document_processing_router
from .api.routes.documents import router as document_router
from .api.routes.health import router as health_router
from .api.routes.search import router as search_router
from .api.routes.workspaces import router as workspace_router
from .core.config import (
    FRONTEND_ASSETS,
    FRONTEND_INDEX,
    ConfigurationError,
    settings,
    validate_production_settings,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)
# HTTP client INFO records can include provider URLs and query parameters.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class RequestObservabilityMiddleware(BaseHTTPMiddleware):
    """Add safe request correlation and response security headers."""

    async def dispatch(self, request, call_next):
        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - keep untrusted exceptions out of server logs
            logger.error("request_failed request_id=%s type=%s", request_id, type(exc).__name__)
            response = JSONResponse(
                status_code=500, content={"detail": "The request could not be completed."}
            )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.environment.lower() == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        logger.info(
            "request_completed request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id, request.method, getattr(request.scope.get("route"), "path", "-"),
            response.status_code,
            (time.perf_counter() - started) * 1000,
        )
        return response


@asynccontextmanager
async def lifespan(_app):
    """Validate deployment configuration without contacting external providers."""

    validate_production_settings()
    yield

app = FastAPI(
    title=settings.application_name,
    description=settings.application_description,
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(RequestObservabilityMiddleware)
origins = [origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()]
if "*" in origins:
    raise ConfigurationError("CORS_ALLOWED_ORIGINS requires explicit trusted origins.")
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )


app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(activity_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(conversations_router, prefix="/api/v1")
app.include_router(document_router, prefix="/api/v1")
app.include_router(document_processing_router, prefix="/api/v1")
app.include_router(document_indexing_router, prefix="/api/v1")
app.include_router(search_router, prefix="/api/v1")
app.include_router(workspace_router, prefix="/api/v1")
app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS), name="frontend-assets")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_, exc: RequestValidationError) -> JSONResponse:
    """Keep field errors without echoing submitted credentials or request bodies."""

    details = [
        {key: error[key] for key in ("loc", "type", "msg")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.exception_handler(ConfigurationError)
async def configuration_error_handler(_, exc: ConfigurationError) -> JSONResponse:
    """Return a safe, actionable response when runtime configuration is missing."""

    logger.error("Configuration unavailable type=%s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_, exc: SQLAlchemyError) -> JSONResponse:
    """Hide database internals while logging a diagnostic server-side."""

    logger.error("Database operation failed type=%s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "The database is temporarily unavailable."},
    )


@app.get("/", include_in_schema=False)
async def serve_frontend() -> FileResponse:
    """Serve the frontend shell from an absolute project path."""

    return FileResponse(FRONTEND_INDEX)
