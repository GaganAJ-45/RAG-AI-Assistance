"""Workspace persistence queries."""

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..models.workspace import Workspace
from ..models.workspace_member import WorkspaceMember


class WorkspaceRepository:
    """Queries for workspace records and accessible-workspace listings."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, workspace_id: int) -> Workspace | None:
        return self.session.get(Workspace, workspace_id)

    def get_accessible(
        self, workspace_id: int, user_id: int
    ) -> Workspace | None:
        statement = select(Workspace).where(
            Workspace.id == workspace_id,
            or_(
                Workspace.owner_id == user_id,
                Workspace.members.any(WorkspaceMember.user_id == user_id),
            ),
        )
        return self.session.scalar(statement)

    def list_accessible(
        self, user_id: int, *, limit: int, offset: int
    ) -> list[tuple[Workspace, str, int]]:
        member_role = (
            select(WorkspaceMember.role)
            .where(
                WorkspaceMember.workspace_id == Workspace.id,
                WorkspaceMember.user_id == user_id,
            )
            .correlate(Workspace)
            .scalar_subquery()
        )
        member_count = (
            select(func.count(WorkspaceMember.id))
            .where(WorkspaceMember.workspace_id == Workspace.id)
            .correlate(Workspace)
            .scalar_subquery()
        )
        effective_role = case(
            (Workspace.owner_id == user_id, "owner"),
            else_=member_role,
        )
        statement = (
            select(Workspace, effective_role, member_count)
            .where(
                or_(
                    Workspace.owner_id == user_id,
                    Workspace.members.any(WorkspaceMember.user_id == user_id),
                )
            )
            .order_by(Workspace.updated_at.desc(), Workspace.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.execute(statement).all())

    def count_accessible(self, user_id: int) -> int:
        statement = select(func.count(Workspace.id)).where(
            or_(
                Workspace.owner_id == user_id,
                Workspace.members.any(WorkspaceMember.user_id == user_id),
            )
        )
        return int(self.session.scalar(statement) or 0)

    def save(self, workspace: Workspace) -> Workspace:
        self.session.add(workspace)
        self.session.commit()
        self.session.refresh(workspace)
        return workspace

    def delete(self, workspace: Workspace) -> None:
        self.session.delete(workspace)
        self.session.commit()
