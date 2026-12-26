"""Protected Gemini embedding and ChromaDB indexing endpoints."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...database.connection import get_db
from ...models.document import Document
from ...models.user import User
from ...rag.indexing.indexing_service import (
    IndexingAlreadyRunningError,
    IndexingArtifactError,
    IndexingNotReadyError,
    get_indexing_history,
    get_indexing_status,
    process_indexing_job,
    queue_indexing,
    session_factory_for,
    validate_indexing_inputs,
)
from ...rag.vector_store.chroma_client import ChromaConfigurationError
from ...repositories.document_repository import DocumentRepository
from ...schemas.document import IndexingJobResponse, IndexingStatusResponse
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    WorkspacePermissionError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents", tags=["document-indexing"]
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
    "/{document_id}/index",
    response_model=IndexingStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_indexing(
    workspace_id: int,
    document_id: int,
    background_tasks: BackgroundTasks,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
    request: Request,
) -> IndexingStatusResponse:
    """Queue Gemini embedding generation and ChromaDB indexing."""

    enforce_rate_limit(
        request, bucket="indexing", limit=settings.expensive_operation_rate_limit_per_window
    )
    try:
        _authorize(session, workspace_id, user.id, write=True)
        document = _document_or_404(session, workspace_id, document_id)
        if document.indexing_status == "indexing":
            raise IndexingAlreadyRunningError
        validate_indexing_inputs(document)
        job = queue_indexing(session, document=document, user_id=user.id)
        background_tasks.add_task(
            process_indexing_job,
            job.id,
            session_factory_for(session),
        )
        return get_indexing_status(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise HTTPException(
            status_code=403, detail="You do not have permission for this action."
        ) from None
    except IndexingAlreadyRunningError:
        raise HTTPException(
            status_code=409, detail="This document is already being indexed."
        ) from None
    except IndexingNotReadyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except IndexingArtifactError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except ChromaConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.get("/{document_id}/indexing", response_model=IndexingStatusResponse)
def indexing_status(
    workspace_id: int,
    document_id: int,
    session: DatabaseSession,
    user: CurrentUser,
) -> IndexingStatusResponse:
    """Return indexing status for an authorized workspace member."""

    try:
        _authorize(session, workspace_id, user.id, write=False)
        document = _document_or_404(session, workspace_id, document_id)
        return get_indexing_status(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None


@router.get("/{document_id}/indexing-jobs", response_model=list[IndexingJobResponse])
def indexing_history(
    workspace_id: int,
    document_id: int,
    session: DatabaseSession,
    user: CurrentUser,
) -> list[IndexingJobResponse]:
    """Return indexing attempts for an authorized workspace member."""

    try:
        _authorize(session, workspace_id, user.id, write=False)
        document = _document_or_404(session, workspace_id, document_id)
        return get_indexing_history(session, document=document)
    except WorkspaceNotFoundError:
        raise _not_found() from None
