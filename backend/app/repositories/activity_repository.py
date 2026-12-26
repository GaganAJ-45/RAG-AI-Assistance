"""Authorized queries for dashboard activity."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models.activity_event import ActivityEvent
from ..models.workspace import Workspace
from ..models.workspace_member import WorkspaceMember


class ActivityRepository:
    """Store and read user-scoped activity events."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        *,
        actor_user_id: int,
        workspace_id: int | None,
        event_type: str,
        entity_type: str,
        entity_id: int | None,
        description: str,
    ) -> ActivityEvent:
        event = ActivityEvent(
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            description=description[:500],
        )
        self.session.add(event)
        return event

    def list_for_user(self, user_id: int, *, limit: int, offset: int) -> list[ActivityEvent]:
        visible_workspace = or_(
            ActivityEvent.workspace_id.is_(None),
            Workspace.owner_id == user_id,
            Workspace.members.any(WorkspaceMember.user_id == user_id),
        )
        statement = (
            select(ActivityEvent)
            .outerjoin(Workspace, Workspace.id == ActivityEvent.workspace_id)
            .where(ActivityEvent.actor_user_id == user_id, visible_workspace)
            .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(statement))

    def count_for_user(self, user_id: int) -> int:
        visible_workspace = or_(
            ActivityEvent.workspace_id.is_(None),
            Workspace.owner_id == user_id,
            Workspace.members.any(WorkspaceMember.user_id == user_id),
        )
        statement = (
            select(func.count(ActivityEvent.id))
            .outerjoin(Workspace, Workspace.id == ActivityEvent.workspace_id)
            .where(ActivityEvent.actor_user_id == user_id, visible_workspace)
        )
        return int(self.session.scalar(statement) or 0)
