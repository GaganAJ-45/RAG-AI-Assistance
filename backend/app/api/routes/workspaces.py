"""Workspace and workspace-membership API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from ...database.connection import get_db
from ...models.user import User
from ...schemas.workspace import (
    AddMemberRequest,
    UpdateMemberRequest,
    WorkspaceCreateRequest,
    WorkspaceDetailResponse,
    WorkspaceListResponse,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from ...services.document_service import DocumentStorageError
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    WorkspacePermissionError,
)
from ...services.workspace_service import (
    DuplicateMemberError,
    MemberNotFoundError,
    OwnerMembershipError,
    add_member,
    create_workspace,
    delete_workspace,
    get_workspace_details,
    list_members,
    list_workspaces,
    remove_member,
    update_member,
    update_workspace,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Workspace not found.")


def _forbidden() -> HTTPException:
    return HTTPException(status_code=403, detail="Workspace owner permission required.")


@router.post("", response_model=WorkspaceResponse, status_code=201)
def create(
    payload: WorkspaceCreateRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> WorkspaceResponse:
    """Create a workspace owned by the authenticated user."""

    workspace = create_workspace(session, owner=user, payload=payload)
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        owner=user,
        current_user_role="owner",
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
        member_count=1,
    )


@router.get("", response_model=WorkspaceListResponse)
def list_all(
    session: DatabaseSession,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> WorkspaceListResponse:
    """List owned and explicitly shared workspaces with pagination."""

    return list_workspaces(session, user_id=user.id, limit=limit, offset=offset)


@router.get("/{workspace_id}", response_model=WorkspaceDetailResponse)
def details(
    workspace_id: int, session: DatabaseSession, user: CurrentUser
) -> WorkspaceDetailResponse:
    """Return details only when the caller is an owner or member."""

    try:
        return get_workspace_details(
            session, workspace_id=workspace_id, user_id=user.id
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
def update(
    workspace_id: int,
    payload: WorkspaceUpdateRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> WorkspaceResponse:
    """Update workspace metadata for its owner only."""

    if payload.name is None and payload.description is None:
        raise HTTPException(status_code=422, detail="No workspace changes supplied.")
    try:
        return update_workspace(
            session,
            workspace_id=workspace_id,
            user_id=user.id,
            payload=payload,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _forbidden() from None


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    workspace_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> Response:
    """Delete an owned workspace and cascade its membership rows."""

    try:
        delete_workspace(session, workspace_id=workspace_id, user_id=user.id)
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _forbidden() from None
    except DocumentStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberResponse])
def members(
    workspace_id: int, session: DatabaseSession, user: CurrentUser
) -> list[WorkspaceMemberResponse]:
    """List the owner and non-owner members for an accessible workspace."""

    try:
        return list_members(session, workspace_id=workspace_id, user_id=user.id)
    except WorkspaceNotFoundError:
        raise _not_found() from None


@router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add(
    workspace_id: int,
    payload: AddMemberRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> WorkspaceMemberResponse:
    """Add an existing user as an editor or viewer; owner-only."""

    try:
        return add_member(
            session,
            workspace_id=workspace_id,
            owner_id=user.id,
            payload=payload,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _forbidden() from None
    except MemberNotFoundError:
        raise HTTPException(status_code=404, detail="User account not found.") from None
    except DuplicateMemberError:
        raise HTTPException(
            status_code=409, detail="User is already a member of this workspace."
        ) from None
    except OwnerMembershipError:
        raise HTTPException(
            status_code=409, detail="The workspace owner is already the owner."
        ) from None


@router.patch(
    "/{workspace_id}/members/{member_id}", response_model=WorkspaceMemberResponse
)
def update_member_role(
    workspace_id: int,
    member_id: int,
    payload: UpdateMemberRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> WorkspaceMemberResponse:
    """Change a non-owner member role; owner-only."""

    try:
        return update_member(
            session,
            workspace_id=workspace_id,
            owner_id=user.id,
            member_id=member_id,
            role=payload.role,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _forbidden() from None


@router.delete("/{workspace_id}/members/{member_id}", status_code=204)
def remove(
    workspace_id: int,
    member_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> Response:
    """Remove a non-owner member; owner-only."""

    try:
        remove_member(
            session,
            workspace_id=workspace_id,
            owner_id=user.id,
            member_id=member_id,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _forbidden() from None
    except OwnerMembershipError:
        raise HTTPException(
            status_code=409, detail="The workspace owner cannot be removed."
        ) from None
    return Response(status_code=204)
