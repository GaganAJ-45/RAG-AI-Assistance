"""Workspace membership persistence queries."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..models.workspace_member import WorkspaceMember


class WorkspaceMemberRepository:
    """Queries for non-owner workspace membership rows."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, workspace_id: int, user_id: int) -> WorkspaceMember | None:
        statement = select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
        return self.session.scalar(statement)

    def list_for_workspace(self, workspace_id: int) -> list[WorkspaceMember]:
        statement = (
            select(WorkspaceMember)
            .where(WorkspaceMember.workspace_id == workspace_id)
            .options(joinedload(WorkspaceMember.user))
            .order_by(WorkspaceMember.joined_at.asc(), WorkspaceMember.id.asc())
        )
        return list(self.session.scalars(statement).all())

    def add(self, membership: WorkspaceMember) -> WorkspaceMember:
        self.session.add(membership)
        self.session.commit()
        self.session.refresh(membership)
        return membership

    def delete(self, membership: WorkspaceMember) -> None:
        self.session.delete(membership)
        self.session.commit()
