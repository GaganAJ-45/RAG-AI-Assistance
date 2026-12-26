"""Activity recording and dashboard timeline workflows."""

from sqlalchemy.orm import Session

from ..models.activity_event import ActivityEvent
from ..repositories.activity_repository import ActivityRepository


def record_activity(
    session: Session,
    *,
    actor_user_id: int,
    workspace_id: int | None,
    event_type: str,
    entity_type: str,
    entity_id: int | None,
    description: str,
) -> ActivityEvent:
    """Stage a safe activity event in the caller's existing transaction."""

    return ActivityRepository(session).add(
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        description=description,
    )


def list_activity(
    session: Session, *, user_id: int, limit: int, offset: int
) -> tuple[int, list[ActivityEvent]]:
    """Return only the caller's activity in currently accessible workspaces."""

    repository = ActivityRepository(session)
    return repository.count_for_user(user_id), repository.list_for_user(
        user_id, limit=limit, offset=offset
    )
