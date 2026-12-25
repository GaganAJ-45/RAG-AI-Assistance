"""Health-check endpoint."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Public response returned by the service health check."""

    status: str
    application: str


@router.get("/health", response_model=HealthResponse, summary="Check API health")
async def health_check() -> HealthResponse:
    """Return a minimal liveness response without touching external services."""

    return HealthResponse(status="healthy", application="Knowledge Assistant")
