"""Workspace-scoped document management endpoints."""

from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...database.connection import get_db
from ...models.user import User
from ...schemas.document import DocumentListResponse, DocumentResponse, UploadResult
from ...services.blob_storage import BlobStorageError
from ...services.document_service import (
    DocumentStorageError,
    DocumentUploadError,
    DuplicateDocumentError,
    StoragePathError,
    UnsupportedDocumentError,
    UploadTooLargeError,
    delete_document,
    get_document,
    get_download_path,
    list_documents,
    upload_document,
)
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    WorkspacePermissionError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents", tags=["documents"]
)
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]
FileUpload = Annotated[UploadFile, File(...)]


def _not_found(message: str = "Document not found.") -> HTTPException:
    return HTTPException(status_code=404, detail=message)


def _permission_denied() -> HTTPException:
    return HTTPException(status_code=403, detail="You do not have permission for this action.")


def _remove_temporary_download(path) -> None:
    path.unlink(missing_ok=True)


@router.post("", response_model=UploadResult, status_code=status.HTTP_201_CREATED)
async def upload(
    workspace_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
    file: FileUpload,
    request: Request,
) -> UploadResult:
    """Upload one validated document into an authorized workspace."""

    enforce_rate_limit(
        request, bucket="upload", limit=settings.expensive_operation_rate_limit_per_window
    )
    try:
        access = get_workspace_access(
            session, workspace_id=workspace_id, user_id=user.id
        )
        if access.role not in {"owner", "editor"}:
            raise WorkspacePermissionError
        return await upload_document(
            session,
            workspace=access.workspace,
            uploader=user,
            upload=file,
        )
    except WorkspaceNotFoundError:
        raise _not_found("Workspace not found.") from None
    except WorkspacePermissionError:
        raise _permission_denied() from None
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from None
    except UnsupportedDocumentError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from None
    except DocumentUploadError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except BlobStorageError:
        raise HTTPException(
            status_code=503, detail="Document storage is temporarily unavailable."
        ) from None


@router.get("", response_model=DocumentListResponse)
def list_all(
    workspace_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=100),
    file_type: Literal["PDF", "DOCX", "TXT"] | None = None,
    status_filter: Literal[
        "uploaded", "pending", "processing", "chunked", "completed", "failed"
    ] | None = Query(default=None, alias="status"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
) -> DocumentListResponse:
    """List authorized document metadata with filtering and pagination."""

    try:
        return list_documents(
            session,
            workspace_id=workspace_id,
            user_id=user.id,
            limit=limit,
            offset=offset,
            search=search.strip() if search else None,
            file_type=file_type,
            status=status_filter,
            sort_order=sort_order,
        )
    except WorkspaceNotFoundError:
        raise _not_found("Workspace not found.") from None


@router.get("/{document_id}", response_model=DocumentResponse)
def details(
    workspace_id: int, document_id: int, session: DatabaseSession, user: CurrentUser
) -> DocumentResponse:
    """Return metadata only when the document belongs to an accessible workspace."""

    try:
        return get_document(
            session,
            workspace_id=workspace_id,
            document_id=document_id,
            user_id=user.id,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None


@router.get("/{document_id}/download")
def download(
    workspace_id: int, document_id: int, session: DatabaseSession, user: CurrentUser
) -> FileResponse:
    """Download the original file through an authorized endpoint."""

    try:
        document, path = get_download_path(
            session,
            workspace_id=workspace_id,
            document_id=document_id,
            user_id=user.id,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except StoragePathError:
        raise _not_found("The document file is unavailable.") from None
    response = FileResponse(
        path, media_type=document.mime_type, filename=document.original_filename
    )
    if settings.storage_backend.lower() == "s3":
        response.background = BackgroundTask(_remove_temporary_download, path)
    return response


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    workspace_id: int,
    document_id: int,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
) -> Response:
    """Delete a document file and its metadata for owner/editor users."""

    try:
        delete_document(
            session,
            workspace_id=workspace_id,
            document_id=document_id,
            user_id=user.id,
        )
    except WorkspaceNotFoundError:
        raise _not_found() from None
    except WorkspacePermissionError:
        raise _permission_denied() from None
    except DocumentStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
