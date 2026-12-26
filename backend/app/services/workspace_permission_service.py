"""Central workspace access and owner-permission checks."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..models.workspace import Workspace
from ..repositories.workspace_member_repository import WorkspaceMemberRepository
from ..repositories.workspace_repository import WorkspaceRepository


class WorkspaceNotFoundError(Exception):
    """Raised when a workspace is missing or inaccessible."""


class WorkspacePermissionError(Exception):
    """Raised when a member lacks the required workspace permission."""


@dataclass(frozen=True)
class WorkspaceAccess:
    """Workspace and effective role for an authenticated user."""

    workspace: Workspace
    role: str


def get_workspace_access(
    session: Session, *, workspace_id: int, user_id: int
) -> WorkspaceAccess:
    """Resolve access without revealing unrelated private workspaces."""

    workspace = WorkspaceRepository(session).get_accessible(workspace_id, user_id)
    if workspace is None:
        raise WorkspaceNotFoundError

    if workspace.owner_id == user_id:
        return WorkspaceAccess(workspace=workspace, role="owner")

    membership = WorkspaceMemberRepository(session).get(workspace_id, user_id)
    if membership is None:
        raise WorkspaceNotFoundError
    return WorkspaceAccess(workspace=workspace, role=membership.role)


def require_owner(access: WorkspaceAccess) -> Workspace:
    """Require owner privileges for workspace administration."""

    if access.role != "owner":
        raise WorkspacePermissionError
    return access.workspace
