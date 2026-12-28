"""Secure document storage and metadata workflows."""

import hashlib
import logging
import tempfile
import uuid
import zipfile
from pathlib import Path, PurePath

from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.config import get_max_upload_size_bytes, get_upload_root, settings
from ..models.document import Document
from ..models.user import User
from ..models.workspace import Workspace
from ..rag.vector_store.chroma_client import ChromaStorageError, delete_document_vectors
from ..repositories.document_repository import DocumentRepository
from ..schemas.document import DocumentListResponse, DocumentResponse, UploadResult
from ..services.workspace_permission_service import (
    WorkspaceAccess,
    WorkspaceNotFoundError,
    WorkspacePermissionError,
    get_workspace_access,
)
from .activity_service import record_activity
from .blob_storage import BlobStorageError, get_blob_storage
from .document_processing.storage import remove_chunks_artifact

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".pdf": ("PDF", "application/pdf"),
    ".docx": (
        "DOCX",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
    ".txt": ("TXT", "text/plain"),
}
CHUNK_SIZE = 1024 * 1024


class DocumentUploadError(Exception):
    """Base class for safe upload validation failures."""


class UnsupportedDocumentError(DocumentUploadError):
    """Raised for unsupported extensions or malformed file structures."""


class EmptyDocumentError(DocumentUploadError):
    """Raised for empty documents or empty text content."""


class UploadTooLargeError(DocumentUploadError):
    """Raised when a document exceeds the configured byte limit."""


class DuplicateDocumentError(DocumentUploadError):
    """Raised when the same content is already in the workspace."""


class StoragePathError(DocumentUploadError):
    """Raised when a stored path is missing or escapes the upload root."""


class DocumentStorageError(DocumentUploadError):
    """Raised when a filesystem operation cannot be completed safely."""


def require_document_access(
    session: Session, *, workspace_id: int, user_id: int, write: bool = False
) -> WorkspaceAccess:
    """Resolve workspace access and optionally require owner/editor permission."""

    access = get_workspace_access(session, workspace_id=workspace_id, user_id=user_id)
    if write and access.role not in {"owner", "editor"}:
        raise WorkspacePermissionError
    return access


def _safe_original_filename(filename: str | None) -> str:
    if not filename:
        raise UnsupportedDocumentError("A filename is required.")
    if len(filename) > 255 or filename in {".", ".."}:
        raise UnsupportedDocumentError("The filename is invalid.")
    if filename != PurePath(filename).name or "/" in filename or "\\" in filename:
        raise UnsupportedDocumentError("Path separators are not allowed in filenames.")
    return filename


def _safe_storage_path(relative_path: str) -> Path:
    root = get_upload_root()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise StoragePathError("The stored document path is invalid.") from exc
    return candidate


def _validate_pdf(path: Path) -> None:
    with path.open("rb") as handle:
        if handle.read(5) != b"%PDF-":
            raise UnsupportedDocumentError("The file is not a valid PDF.")


def _validate_docx(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise UnsupportedDocumentError("The file is not a valid DOCX document.")
            if archive.testzip() is not None:
                raise UnsupportedDocumentError("The DOCX archive is corrupted.")
    except zipfile.BadZipFile as exc:
        raise UnsupportedDocumentError("The file is not a valid DOCX document.") from exc


def _validate_txt(path: Path) -> None:
    try:
        content = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsupportedDocumentError("The TXT file must be valid UTF-8 text.") from exc
    if not content.strip() or "\x00" in content:
        raise EmptyDocumentError("The TXT file is empty or contains binary data.")


def _validate_file(path: Path, file_type: str) -> None:
    if path.stat().st_size <= 0:
        raise EmptyDocumentError("Empty files are not allowed.")
    if file_type == "PDF":
        _validate_pdf(path)
    elif file_type == "DOCX":
        _validate_docx(path)
    else:
        _validate_txt(path)


async def _stream_to_temp(upload: UploadFile, directory: Path) -> tuple[Path, int, str]:
    directory.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    total_size = 0
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=directory, prefix=".upload-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            while chunk := await upload.read(CHUNK_SIZE):
                total_size += len(chunk)
                if total_size > get_max_upload_size_bytes():
                    raise UploadTooLargeError(
                        f"The document exceeds the {settings.max_upload_size_mb} MB size limit."
                    )
                hasher.update(chunk)
                temporary.write(chunk)
        return temporary_path, total_size, hasher.hexdigest()
    except Exception:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()


def _document_response(document: Document) -> DocumentResponse:
    return DocumentResponse.model_validate(document)


async def upload_document(
    session: Session,
    *,
    workspace: Workspace,
    uploader: User,
    upload: UploadFile,
) -> UploadResult:
    """Stream, validate, persist and record one document upload."""

    original_filename = _safe_original_filename(upload.filename)
    extension = Path(original_filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocumentError("Only PDF, DOCX and TXT files are supported.")
    file_type, mime_type = SUPPORTED_EXTENSIONS[extension]
    provided_mime = (upload.content_type or "").lower().split(";", 1)[0].strip()
    generic_mimes = {"", "application/octet-stream", "binary/octet-stream", "application/unknown"}
    if provided_mime not in generic_mimes and provided_mime != mime_type:
        raise UnsupportedDocumentError("The file content type does not match its extension.")
    workspace_directory = get_upload_root() / "workspaces" / str(workspace.id)
    temporary_path, file_size, checksum = await _stream_to_temp(upload, workspace_directory)
    final_path: Path | None = None
    try:
        _validate_file(temporary_path, file_type)
        repository = DocumentRepository(session)
        if repository.get_by_checksum(workspace.id, checksum) is not None:
            raise DuplicateDocumentError("This document is already in the workspace.")

        stored_filename = f"{uuid.uuid4().hex}{extension}"
        relative_path = Path("workspaces") / str(workspace.id) / stored_filename
        relative_key = relative_path.as_posix()
        storage = get_blob_storage("uploads")
        if storage.remote:
            storage.put_file(temporary_path, relative_key)
        else:
            final_path = _safe_storage_path(relative_key)
            final_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.replace(final_path)
        document = Document(
            workspace_id=workspace.id,
            uploaded_by=uploader.id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=relative_key,
            file_type=file_type,
            mime_type=mime_type,
            file_size=file_size,
            checksum=checksum,
            status="uploaded",
            workspace=workspace,
            uploader=uploader,
        )
        try:
            document = repository.add(document)
        except IntegrityError as exc:
            session.rollback()
            raise DuplicateDocumentError(
                "This document is already in the workspace."
            ) from exc
        record_activity(
            session, actor_user_id=uploader.id, workspace_id=workspace.id,
            event_type="document_uploaded", entity_type="document", entity_id=document.id,
            description=f"Uploaded document {document.original_filename}.",
        )
        session.commit()
        session.refresh(document)
        return UploadResult(
            **_document_response(document).model_dump(),
            processing_message="Uploaded — awaiting processing.",
        )
    except Exception:
        if final_path is not None:
            final_path.unlink(missing_ok=True)
        raise
    finally:
        temporary_path.unlink(missing_ok=True)


def list_documents(
    session: Session,
    *,
    workspace_id: int,
    user_id: int,
    limit: int,
    offset: int,
    search: str | None,
    file_type: str | None,
    status: str | None,
    sort_order: str,
) -> DocumentListResponse:
    """List metadata only after workspace access is verified."""

    require_document_access(session, workspace_id=workspace_id, user_id=user_id)
    repository = DocumentRepository(session)
    documents = repository.list_in_workspace(
        workspace_id,
        limit=limit,
        offset=offset,
        search=search,
        file_type=file_type,
        status=status,
        sort_order=sort_order,
    )
    return DocumentListResponse(
        items=[_document_response(document) for document in documents],
        limit=limit,
        offset=offset,
        total=repository.count_in_workspace(
            workspace_id, search=search, file_type=file_type, status=status
        ),
    )


def get_document(
    session: Session, *, workspace_id: int, document_id: int, user_id: int
) -> DocumentResponse:
    """Return metadata for an authorized document in the requested workspace."""

    require_document_access(session, workspace_id=workspace_id, user_id=user_id)
    document = DocumentRepository(session).get_in_workspace(workspace_id, document_id)
    if document is None:
        raise WorkspaceNotFoundError
    return _document_response(document)


def get_download_path(
    session: Session, *, workspace_id: int, document_id: int, user_id: int
) -> tuple[Document, Path]:
    """Return a validated physical path for an authorized download."""

    require_document_access(session, workspace_id=workspace_id, user_id=user_id)
    document = DocumentRepository(session).get_in_workspace(workspace_id, document_id)
    if document is None:
        raise WorkspaceNotFoundError
    try:
        path = get_blob_storage("uploads").materialize(
            document.storage_path, get_upload_root()
        )
    except (BlobStorageError, OSError) as exc:
        raise StoragePathError("The document file is no longer available.") from exc
    return document, path


def delete_document(
    session: Session, *, workspace_id: int, document_id: int, user_id: int
) -> None:
    """Delete a document file and metadata for an owner/editor."""

    require_document_access(session, workspace_id=workspace_id, user_id=user_id, write=True)
    repository = DocumentRepository(session)
    document = repository.get_in_workspace(workspace_id, document_id)
    if document is None:
        raise WorkspaceNotFoundError
    storage = get_blob_storage("uploads")
    path = _safe_storage_path(document.storage_path) if not storage.remote else None
    try:
        delete_document_vectors(
            workspace_id=document.workspace_id, document_id=document.id
        )
        remove_chunks_artifact(document.processed_storage_path)
        if storage.remote:
            storage.delete(document.storage_path)
        else:
            path.unlink(missing_ok=True)
    except (BlobStorageError, OSError, ValueError) as exc:
        logger.error("Unable to remove stored document %s type=%s", document.id, type(exc).__name__)
        raise DocumentStorageError("The document could not be removed safely.") from exc
    except ChromaStorageError as exc:
        logger.error("Unable to remove vectors for document %s", document.id)
        raise DocumentStorageError("The document vectors could not be removed safely.") from exc
    repository.delete(document)
    record_activity(
        session, actor_user_id=user_id, workspace_id=workspace_id,
        event_type="document_deleted", entity_type="document", entity_id=document_id,
        description=f"Deleted document {document.original_filename}.",
    )
    session.commit()
