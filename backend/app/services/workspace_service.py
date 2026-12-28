"""Workspace and membership business workflows."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models.user import User
from ..models.workspace import Workspace
from ..models.workspace_member import WorkspaceMember
from ..rag.vector_store.chroma_client import ChromaStorageError, delete_document_vectors
from ..repositories.user_repository import UserRepository
from ..repositories.workspace_member_repository import WorkspaceMemberRepository
from ..repositories.workspace_repository import WorkspaceRepository
from ..schemas.workspace import (
    AddMemberRequest,
    WorkspaceCreateRequest,
    WorkspaceDetailResponse,
    WorkspaceListResponse,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from .activity_service import record_activity
from .blob_storage import BlobStorageError, get_blob_storage
from .document_processing.storage import remove_chunks_artifact
from .document_service import DocumentStorageError, _safe_storage_path
from .workspace_permission_service import (
    WorkspaceNotFoundError,
    get_workspace_access,
    require_owner,
)


class MemberNotFoundError(Exception):
    """Raised when a requested registered user or member is missing."""


class DuplicateMemberError(Exception):
    """Raised when a workspace membership already exists."""


class OwnerMembershipError(Exception):
    """Raised when an operation attempts to duplicate or remove ownership."""


def _workspace_response(
    workspace: Workspace, role: str, member_count: int
) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        owner=workspace.owner,
        current_user_role=role,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
        member_count=member_count,
    )


def create_workspace(
    session: Session, *, owner: User, payload: WorkspaceCreateRequest
) -> Workspace:
    """Create a workspace owned by the authenticated user."""

    workspace = Workspace(
        name=payload.name,
        description=payload.description,
        owner_id=owner.id,
        owner=owner,
    )
    workspace = WorkspaceRepository(session).save(workspace)
    record_activity(
        session, actor_user_id=owner.id, workspace_id=workspace.id,
        event_type="workspace_created", entity_type="workspace", entity_id=workspace.id,
        description=f"Created workspace {workspace.name}.",
    )
    session.commit()
    return workspace


def list_workspaces(
    session: Session, *, user_id: int, limit: int, offset: int
) -> WorkspaceListResponse:
    """Return only owned or explicitly shared workspaces."""

    repository = WorkspaceRepository(session)
    rows = repository.list_accessible(user_id, limit=limit, offset=offset)
    return WorkspaceListResponse(
        items=[
            _workspace_response(workspace, role, count + 1)
            for workspace, role, count in rows
        ],
        limit=limit,
        offset=offset,
        total=repository.count_accessible(user_id),
    )


def get_workspace_details(
    session: Session, *, workspace_id: int, user_id: int
) -> WorkspaceDetailResponse:
    """Return workspace details and members for an authorized user."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    members = [
        WorkspaceMemberResponse(
            user_id=access.workspace.owner.id,
            full_name=access.workspace.owner.full_name,
            email=access.workspace.owner.email,
            role="owner",
            joined_at=access.workspace.created_at,
        )
    ]
    members.extend(
        WorkspaceMemberResponse(
            user_id=membership.user.id,
            full_name=membership.user.full_name,
            email=membership.user.email,
            role=membership.role,
            joined_at=membership.joined_at,
        )
        for membership in WorkspaceMemberRepository(session).list_for_workspace(
            workspace_id
        )
    )
    return WorkspaceDetailResponse(
        **_workspace_response(
            access.workspace,
            access.role,
            len(members),
        ).model_dump(),
        members=members,
    )


def update_workspace(
    session: Session,
    *,
    workspace_id: int,
    user_id: int,
    payload: WorkspaceUpdateRequest,
) -> WorkspaceResponse:
    """Update workspace metadata for the owner only."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    workspace = require_owner(access)
    if payload.name is not None:
        workspace.name = payload.name
    if payload.description is not None:
        workspace.description = payload.description
    workspace.updated_at = datetime.now(UTC)
    record_activity(
        session, actor_user_id=user_id, workspace_id=workspace.id,
        event_type="workspace_updated", entity_type="workspace", entity_id=workspace.id,
        description=f"Updated workspace {workspace.name}.",
    )
    session.commit()
    session.refresh(workspace)
    member_count = (
        len(WorkspaceMemberRepository(session).list_for_workspace(workspace_id)) + 1
    )
    return _workspace_response(workspace, "owner", member_count)


def delete_workspace(session: Session, *, workspace_id: int, user_id: int) -> None:
    """Delete a workspace after cleaning its files and workspace-scoped vectors."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    workspace = require_owner(access)
    record_activity(
        session, actor_user_id=user_id, workspace_id=workspace.id,
        event_type="workspace_deleted", entity_type="workspace", entity_id=workspace.id,
        description=f"Deleted workspace {workspace.name}.",
    )
    try:
        for document in list(workspace.documents):
            delete_document_vectors(
                workspace_id=document.workspace_id, document_id=document.id
            )
            remove_chunks_artifact(document.processed_storage_path)
            storage = get_blob_storage("uploads")
            if storage.remote:
                storage.delete(document.storage_path)
            else:
                _safe_storage_path(document.storage_path).unlink(missing_ok=True)
    except (BlobStorageError, OSError, ValueError, ChromaStorageError) as exc:
        session.rollback()
        raise DocumentStorageError(
            "The workspace could not be removed safely because stored document data could not be cleaned up."
        ) from exc
    WorkspaceRepository(session).delete(workspace)


def list_members(
    session: Session, *, workspace_id: int, user_id: int
) -> list[WorkspaceMemberResponse]:
    """List the owner and all non-owner members for an accessible workspace."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    members = [
        WorkspaceMemberResponse(
            user_id=access.workspace.owner.id,
            full_name=access.workspace.owner.full_name,
            email=access.workspace.owner.email,
            role="owner",
            joined_at=access.workspace.created_at,
        )
    ]
    members.extend(
        WorkspaceMemberResponse(
            user_id=membership.user.id,
            full_name=membership.user.full_name,
            email=membership.user.email,
            role=membership.role,
            joined_at=membership.joined_at,
        )
        for membership in WorkspaceMemberRepository(session).list_for_workspace(
            workspace_id
        )
    )
    return members


def add_member(
    session: Session,
    *,
    workspace_id: int,
    owner_id: int,
    payload: AddMemberRequest,
) -> WorkspaceMemberResponse:
    """Add an existing registered user as editor or viewer."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=owner_id)
    require_owner(access)
    user = UserRepository(session).get_by_email(str(payload.email).strip().lower())
    if user is None:
        raise MemberNotFoundError
    if user.id == owner_id:
        raise OwnerMembershipError
    members = WorkspaceMemberRepository(session)
    if members.get(workspace_id, user.id) is not None:
        raise DuplicateMemberError
    membership = WorkspaceMember(
        workspace_id=workspace_id, user_id=user.id, role=payload.role, user=user
    )
    try:
        members.add(membership)
    except IntegrityError as exc:
        session.rollback()
        raise DuplicateMemberError from exc
    record_activity(
        session, actor_user_id=owner_id, workspace_id=workspace_id,
        event_type="member_added", entity_type="user", entity_id=user.id,
        description=f"Added {user.full_name} to the workspace.",
    )
    session.commit()
    return WorkspaceMemberResponse(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=membership.role,
        joined_at=membership.joined_at,
    )


def update_member(
    session: Session,
    *,
    workspace_id: int,
    owner_id: int,
    member_id: int,
    role: str,
) -> WorkspaceMemberResponse:
    """Change an existing non-owner member between editor and viewer."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=owner_id)
    require_owner(access)
    membership = WorkspaceMemberRepository(session).get(workspace_id, member_id)
    if membership is None:
        raise WorkspaceNotFoundError
    membership.role = role
    record_activity(
        session, actor_user_id=owner_id, workspace_id=workspace_id,
        event_type="member_role_changed", entity_type="user", entity_id=membership.user_id,
        description=f"Changed {membership.user.full_name}'s workspace role to {role}.",
    )
    session.commit()
    session.refresh(membership)
    return WorkspaceMemberResponse(
        user_id=membership.user.id,
        full_name=membership.user.full_name,
        email=membership.user.email,
        role=membership.role,
        joined_at=membership.joined_at,
    )


def remove_member(
    session: Session, *, workspace_id: int, owner_id: int, member_id: int
) -> None:
    """Remove a non-owner member from an owned workspace."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=owner_id)
    require_owner(access)
    if member_id == owner_id:
        raise OwnerMembershipError
    membership = WorkspaceMemberRepository(session).get(workspace_id, member_id)
    if membership is None:
        raise WorkspaceNotFoundError
    WorkspaceMemberRepository(session).delete(membership)
    record_activity(
        session, actor_user_id=owner_id, workspace_id=workspace_id,
        event_type="member_removed", entity_type="user", entity_id=member_id,
        description="Removed a member from the workspace.",
    )
    session.commit()
