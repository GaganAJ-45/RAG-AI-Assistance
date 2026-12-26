"""Activity API schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ActivityResponse(BaseModel):
    """One safe dashboard activity item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int
    workspace_id: int | None
    event_type: str
    entity_type: str
    entity_id: int | None
    description: str
    created_at: datetime


class ActivityListResponse(BaseModel):
    """Paginated activity response."""

    items: list[ActivityResponse]
    total: int
    limit: int
    offset: int
