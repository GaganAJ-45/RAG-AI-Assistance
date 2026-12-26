"""Protected document extraction and chunking endpoints."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...database.connection import get_db
from ...models.document import Document
from ...models.user import User
from ...repositories.document_repository import DocumentRepository
from ...schemas.document import ProcessingJobResponse, ProcessingStatusResponse
from ...services.document_processing.processing_service import (
    ProcessingAlreadyRunningError,
    get_processing_history,
    get_processing_status,
    process_document_job,
    queue_processing,
    session_factory_for,
)
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    WorkspacePermissionError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents", tags=["document-processing"]
)
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Document not found.")


def _document_or_404(session: Session, workspace_id: int, document_id: int) -> Document:
    document = DocumentRepository(session).get_in_workspace(workspace_id, document_id)
    if document is None:
        raise _not_found()
    return document


def _authorize(session: Session, workspace_id: int, user_id: int, *, write: bool) -> None:
    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    if write and access.role not in {"owner", "editor"}:
        raise WorkspacePermissionError


@router.post(
    "/{document_id}/process",
    response_model=ProcessingStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_processing(
    workspace_id: int,
    document_id: int,
    background_tasks: BackgroundTasks,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
    request: Request,
) -> ProcessingStatusResponse:
    """Queue extraction and LlamaIndex chunking for an authorized document."""

    enforce_rate_limit(
        request, bucket="processing", limit=settings.expensive_operation_rate_limit_per_window
    )
    try:
        _authorize(session, workspace_id, user.id, write=True)
        document = _document_or_404(session, workspace_id, document_id)
        job = queue_processing(session, document=document, user_id=user.id)
        background_tasks.add_task(
            process_document_job,
            job.id,
            session_factory_for(session),
        )
        return get_processing_status(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise HTTPException(
            status_code=403, detail="You do not have permission for this action."
        ) from None
    except ProcessingAlreadyRunningError:
        raise HTTPException(
            status_code=409, detail="This document is already being processed."
        ) from None


@router.get("/{document_id}/processing", response_model=ProcessingStatusResponse)
def processing_status(
    workspace_id: int,
    document_id: int,
    session: DatabaseSession,
    user: CurrentUser,
) -> ProcessingStatusResponse:
    """Return status and the latest job for an authorized workspace member."""

    try:
        _authorize(session, workspace_id, user.id, write=False)
        document = _document_or_404(session, workspace_id, document_id)
        return get_processing_status(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None


@router.get("/{document_id}/processing/history", response_model=list[ProcessingJobResponse])
def processing_history(
    workspace_id: int,
    document_id: int,
    session: DatabaseSession,
    user: CurrentUser,
) -> list[ProcessingJobResponse]:
    """Return processing attempts for an authorized workspace member."""

    try:
        _authorize(session, workspace_id, user.id, write=False)
        document = _document_or_404(session, workspace_id, document_id)
        return get_processing_history(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None
