"""Private conversation management endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from ...database.connection import get_db
from ...models.user import User
from ...schemas.conversation import (
    ConversationDetail,
    ConversationListResponse,
    ConversationMessage,
    ConversationSummary,
    ConversationUpdate,
)
from ...services.conversation_service import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
)
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(
    prefix="/workspaces/{workspace_id}/conversations", tags=["conversations"]
)
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


def _workspace_access_or_404(
    session: Session, *, workspace_id: int, user_id: int
) -> None:
    try:
        get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    except WorkspaceNotFoundError:
        raise HTTPException(status_code=404, detail="Workspace not found.") from None


@router.get("", response_model=ConversationListResponse)
def list_conversations(
    workspace_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ConversationListResponse:
    """List only the authenticated user's private conversations."""

    _workspace_access_or_404(session, workspace_id=workspace_id, user_id=user.id)
    total, rows = ConversationService(session).list_conversations(
        workspace_id=workspace_id, user_id=user.id, limit=limit, offset=offset
    )
    return ConversationListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            ConversationSummary(
                id=conversation.id,
                workspace_id=conversation.workspace_id,
                title=conversation.title,
                created_at=conversation.created_at,
                updated_at=conversation.updated_at,
                last_message_at=conversation.last_message_at,
                message_count=int(message_count),
            )
            for conversation, message_count in rows
        ],
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    workspace_id: int,
    conversation_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    message_limit: int = Query(default=100, ge=1, le=200),
    message_offset: int = Query(default=0, ge=0),
) -> ConversationDetail:
    """Return one private conversation in chronological message order."""

    _workspace_access_or_404(session, workspace_id=workspace_id, user_id=user.id)
    try:
        conversation, total, messages = ConversationService(session).get_details(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user.id,
            message_limit=message_limit,
            message_offset=message_offset,
        )
    except ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found.") from None
    return ConversationDetail(
        id=conversation.id,
        workspace_id=conversation.workspace_id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        last_message_at=conversation.last_message_at,
        total_messages=total,
        messages=[ConversationMessage.model_validate(message) for message in messages],
    )


@router.patch("/{conversation_id}", response_model=ConversationSummary)
def rename_conversation(
    workspace_id: int,
    conversation_id: int,
    request: ConversationUpdate,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> ConversationSummary:
    """Rename only a conversation owned by the authenticated user."""

    _workspace_access_or_404(session, workspace_id=workspace_id, user_id=user.id)
    try:
        conversation = ConversationService(session).rename(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user.id,
            title=request.title,
        )
    except ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found.") from None
    except ConversationValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return ConversationSummary(
        id=conversation.id,
        workspace_id=conversation.workspace_id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        last_message_at=conversation.last_message_at,
        message_count=len(conversation.messages),
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    workspace_id: int,
    conversation_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> Response:
    """Delete one private conversation and its messages."""

    _workspace_access_or_404(session, workspace_id=workspace_id, user_id=user.id)
    try:
        ConversationService(session).delete(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user.id,
        )
    except ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found.") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
