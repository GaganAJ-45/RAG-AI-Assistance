"""Queue and execute extraction/chunking jobs."""

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session, sessionmaker

from ...core.config import get_upload_root
from ...models.document import Document
from ...models.document_processing_job import DocumentProcessingJob
from ...repositories.document_processing_repository import DocumentProcessingRepository
from ...schemas.document import ProcessingJobResponse, ProcessingStatusResponse
from ..activity_service import record_activity
from ..blob_storage import get_blob_storage
from .chunking import build_chunks
from .extraction import ProcessingExtractionError, extract_document
from .storage import write_chunks_artifact

logger = logging.getLogger(__name__)


class ProcessingAlreadyRunningError(Exception):
    """Raised when a document already has an active processing job."""


def _now() -> datetime:
    return datetime.now(UTC)


def _latest_status(session: Session, document: Document) -> ProcessingStatusResponse:
    latest = DocumentProcessingRepository(session).latest(document.id)
    return ProcessingStatusResponse(
        document_id=document.id,
        document_status=document.status,
        current_stage=latest.current_stage if latest else None,
        total_chunks=document.total_chunks,
        extracted_character_count=document.extracted_character_count,
        processed_at=document.processed_at,
        processing_error=document.processing_error,
        latest_job=ProcessingJobResponse.model_validate(latest) if latest else None,
    )


def queue_processing(session: Session, *, document: Document, user_id: int) -> DocumentProcessingJob:
    """Create one processing attempt and mark the document as processing."""

    repository = DocumentProcessingRepository(session)
    if repository.active(document.id) is not None or document.status == "processing":
        raise ProcessingAlreadyRunningError
    job = DocumentProcessingJob(
        document_id=document.id,
        started_by=user_id,
        attempt_number=repository.next_attempt_number(document.id),
        status="processing",
        current_stage="queued",
        started_at=_now(),
    )
    document.status = "processing"
    document.processing_error = None
    document.total_chunks = None
    document.extracted_character_count = None
    document.processed_at = None
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def get_processing_status(session: Session, *, document: Document) -> ProcessingStatusResponse:
    """Return the current status for an already-authorized document."""

    return _latest_status(session, document)


def get_processing_history(
    session: Session, *, document: Document
) -> list[ProcessingJobResponse]:
    """Return attempts newest first for an already-authorized document."""

    return [
        ProcessingJobResponse.model_validate(job)
        for job in DocumentProcessingRepository(session).history(document.id)
    ]


def _failure_details(error: Exception) -> tuple[str, str]:
    if isinstance(error, ProcessingExtractionError):
        return error.code, str(error)
    if isinstance(error, ValueError):
        return "processing_configuration_error", "Check the document and chunking settings."
    if isinstance(error, OSError):
        return "storage_error", "The processed document could not be stored safely."
    return "processing_failed", "The document could not be processed."


def process_document_job(
    job_id: int,
    session_factory: sessionmaker[Session],
) -> None:
    """Execute one job in a separate session and persist safe progress states."""

    with session_factory() as session:
        job = session.get(DocumentProcessingJob, job_id)
        if job is None or job.status != "processing":
            return
        document = session.get(Document, job.document_id)
        if document is None:
            return
        source_path = None
        source_storage = None
        try:
            job.current_stage = "extracting"
            session.commit()
            source_storage = get_blob_storage("uploads")
            source_path = source_storage.materialize(
                document.storage_path, get_upload_root() / ".cache"
            )
            extracted = extract_document(source_path, document.file_type)
            if source_storage.remote:
                source_path.unlink(missing_ok=True)

            job.current_stage = "chunking"
            job.extracted_character_count = extracted.character_count
            session.commit()
            chunks = build_chunks(
                extracted,
                document_id=document.id,
                workspace_id=document.workspace_id,
                owner_user_id=document.uploaded_by,
                original_filename=document.original_filename,
                file_type=document.file_type,
            )

            job.current_stage = "storing"
            session.commit()
            relative_path = write_chunks_artifact(
                workspace_id=document.workspace_id,
                document_id=document.id,
                original_filename=document.original_filename,
                file_type=document.file_type,
                character_count=extracted.character_count,
                chunks=chunks,
            )
            completed_at = _now()
            document.status = "chunked"
            document.processed_storage_path = relative_path
            document.extracted_character_count = extracted.character_count
            document.total_chunks = len(chunks)
            document.processed_at = completed_at
            document.processing_error = None
            job.status = "chunked"
            job.current_stage = "completed"
            job.total_chunks = len(chunks)
            job.extracted_character_count = extracted.character_count
            job.completed_at = completed_at
            session.commit()
            record_activity(
                session, actor_user_id=job.started_by, workspace_id=document.workspace_id,
                event_type="document_processed", entity_type="document", entity_id=document.id,
                description=f"Processed document {document.original_filename}.",
            )
            session.commit()
        except Exception as error:  # noqa: BLE001 - record failures from all document parsers
            if source_storage is not None and source_storage.remote and source_path is not None:
                source_path.unlink(missing_ok=True)
            code, message = _failure_details(error)
            logger.error("Document processing job %s failed code=%s", job_id, code)
            document.status = "failed"
            document.processing_error = message[:1000]
            job.status = "failed"
            job.current_stage = "failed"
            job.error_code = code[:50]
            job.error_message = message[:1000]
            job.completed_at = _now()
            session.commit()
            record_activity(
                session, actor_user_id=job.started_by, workspace_id=document.workspace_id,
                event_type="document_processing_failed", entity_type="document", entity_id=document.id,
                description=f"Document processing failed for {document.original_filename}.",
            )
            session.commit()


def session_factory_for(session: Session) -> sessionmaker[Session]:
    """Build a background-safe factory from the request's configured engine."""

    return sessionmaker(
        bind=session.get_bind(),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
