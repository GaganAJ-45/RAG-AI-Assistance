"""Authenticated dashboard activity endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...database.connection import get_db
from ...models.user import User
from ...schemas.activity import ActivityListResponse, ActivityResponse
from ...services.activity_service import list_activity
from ..dependencies import get_current_user

router = APIRouter(prefix="/activity", tags=["activity"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=ActivityListResponse)
def get_activity(
    session: DatabaseSession,
    user: CurrentUser,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ActivityListResponse:
    """Return the authenticated user's activity in accessible workspaces."""

    total, items = list_activity(session, user_id=user.id, limit=limit, offset=offset)
    return ActivityListResponse(
        items=[ActivityResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
