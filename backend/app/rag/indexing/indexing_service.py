"""Coordinate processed chunk loading, Gemini embeddings and Chroma upserts."""

import logging
from datetime import UTC, datetime
from itertools import batched

from llama_index.core.schema import MetadataMode
from sqlalchemy.orm import Session, sessionmaker

from ...core.config import settings
from ...models.document import Document
from ...models.document_indexing_job import DocumentIndexingJob
from ...repositories.document_indexing_repository import DocumentIndexingRepository
from ...schemas.document import IndexingJobResponse, IndexingStatusResponse
from ...services.activity_service import record_activity
from ..embeddings.embedding_config import require_embedding_configuration
from ..embeddings.embedding_service import EmbeddingError, GeminiEmbeddingService
from ..vector_store.chroma_client import (
    ChromaConfigurationError,
    ChromaService,
    configured_chroma_service,
)
from .chunk_reader import IndexingInputError, read_chunk_nodes

logger = logging.getLogger(__name__)


class IndexingAlreadyRunningError(Exception):
    """Raised when a document already has an active indexing job."""


class IndexingNotReadyError(Exception):
    """Raised when text processing has not completed."""


class IndexingArtifactError(Exception):
    """Raised when processed chunks cannot be indexed."""


def _now() -> datetime:
    return datetime.now(UTC)


def _latest_status(session: Session, document: Document) -> IndexingStatusResponse:
    latest = DocumentIndexingRepository(session).latest(document.id)
    return IndexingStatusResponse(
        document_id=document.id,
        indexing_status=document.indexing_status,
        current_stage=latest.current_stage if latest else None,
        total_chunks=latest.total_chunks if latest else document.total_chunks,
        indexed_chunks=(
            latest.indexed_chunks
            if latest and latest.indexed_chunks is not None
            else document.indexed_chunk_count
        ),
        embedding_model_name=document.embedding_model_name,
        embedding_dimensions=document.embedding_dimensions,
        indexed_at=document.indexed_at,
        indexing_error=document.indexing_error,
        latest_job=IndexingJobResponse.model_validate(latest) if latest else None,
    )


def validate_indexing_inputs(document: Document) -> None:
    """Validate provider, text-processing and collection prerequisites."""

    require_embedding_configuration()
    if document.status != "chunked":
        raise IndexingNotReadyError(
            "The document must be successfully chunked before indexing."
        )
    try:
        nodes = read_chunk_nodes(document)
    except IndexingInputError as exc:
        raise IndexingArtifactError(str(exc)) from exc
    if not nodes:
        raise IndexingArtifactError("The processed chunk artifact contains no chunks.")
    configured_chroma_service().validate_compatibility()


def queue_indexing(
    session: Session, *, document: Document, user_id: int
) -> DocumentIndexingJob:
    """Create one indexing attempt and mark the document as indexing."""

    repository = DocumentIndexingRepository(session)
    if repository.active(document.id) is not None or document.indexing_status == "indexing":
        raise IndexingAlreadyRunningError
    job = DocumentIndexingJob(
        document_id=document.id,
        workspace_id=document.workspace_id,
        started_by=user_id,
        attempt_number=repository.next_attempt_number(document.id),
        status="indexing",
        current_stage="queued",
        embedding_model_name=settings.gemini_embedding_model,
        embedding_dimensions=settings.gemini_embedding_dimensions,
        started_at=_now(),
    )
    document.indexing_status = "indexing"
    document.indexed_chunk_count = 0
    document.embedding_model_name = settings.gemini_embedding_model
    document.embedding_dimensions = settings.gemini_embedding_dimensions
    document.indexed_at = None
    document.indexing_error = None
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def get_indexing_status(
    session: Session, *, document: Document
) -> IndexingStatusResponse:
    """Return the current status for an already-authorized document."""

    return _latest_status(session, document)


def get_indexing_history(
    session: Session, *, document: Document
) -> list[IndexingJobResponse]:
    """Return indexing attempts newest first."""

    return [
        IndexingJobResponse.model_validate(job)
        for job in DocumentIndexingRepository(session).history(document.id)
    ]


def _failure_details(error: Exception) -> tuple[str, str]:
    if isinstance(error, EmbeddingError):
        return error.code, str(error)
    if isinstance(error, (IndexingInputError, IndexingArtifactError)):
        return "invalid_processed_chunks", str(error)
    if isinstance(error, ChromaConfigurationError):
        return "incompatible_vector_collection", str(error)
    return "indexing_failed", "The document could not be indexed."


def process_indexing_job(
    job_id: int,
    session_factory: sessionmaker[Session],
    embedding_service: GeminiEmbeddingService | None = None,
    chroma_service: ChromaService | None = None,
) -> None:
    """Execute one indexing job in a separate session."""

    with session_factory() as session:
        job = session.get(DocumentIndexingJob, job_id)
        if job is None or job.status != "indexing":
            return
        document = session.get(Document, job.document_id)
        if document is None:
            return
        embedding_service = embedding_service or GeminiEmbeddingService()
        try:
            chroma_service = chroma_service or configured_chroma_service()
            job.current_stage = "loading_chunks"
            session.commit()
            nodes = read_chunk_nodes(document)
            job.total_chunks = len(nodes)
            job.embedding_model_name = embedding_service.model_name
            session.commit()

            job.current_stage = "embedding"
            session.commit()
            embedding_result = embedding_service.embed_texts(
                [node.get_content(metadata_mode=MetadataMode.NONE) for node in nodes]
            )
            chroma_service.set_embedding_dimensions(embedding_result.dimensions)
            job.embedding_dimensions = embedding_result.dimensions
            session.commit()

            old_ids = set(
                chroma_service.document_vector_ids(
                    workspace_id=document.workspace_id, document_id=document.id
                )
            )
            job.current_stage = "upserting_vectors"
            job.indexed_chunks = 0
            session.commit()
            for node_batch, embedding_batch in zip(
                batched(nodes, settings.embedding_batch_size),
                batched(embedding_result.embeddings, settings.embedding_batch_size),
                strict=True,
            ):
                node_list = list(node_batch)
                embedding_list = list(embedding_batch)
                chroma_service.upsert_nodes(node_list, embeddings=embedding_list)
                job.indexed_chunks = (job.indexed_chunks or 0) + len(node_list)
                session.commit()

            new_ids = {node.node_id for node in nodes}
            stale_ids = list(old_ids - new_ids)
            if stale_ids:
                job.current_stage = "removing_stale_vectors"
                session.commit()
                chroma_service.collection.delete(ids=stale_ids)

            completed_at = _now()
            document.indexing_status = "indexed"
            document.indexed_chunk_count = len(nodes)
            document.embedding_model_name = embedding_service.model_name
            document.embedding_dimensions = embedding_result.dimensions
            document.indexed_at = completed_at
            document.indexing_error = None
            job.status = "indexed"
            job.current_stage = "completed"
            job.completed_at = completed_at
            session.commit()
            record_activity(
                session, actor_user_id=job.started_by, workspace_id=document.workspace_id,
                event_type="document_indexed", entity_type="document", entity_id=document.id,
                description=f"Indexed document {document.original_filename}.",
            )
            session.commit()
        except Exception as error:  # noqa: BLE001 - record unexpected provider failures safely
            code, message = _failure_details(error)
            logger.error("Document indexing job %s failed code=%s", job_id, code)
            document.indexing_status = "failed"
            document.indexing_error = message[:1000]
            job.status = "failed"
            job.current_stage = "failed"
            job.error_code = code[:50]
            job.error_message = message[:1000]
            job.completed_at = _now()
            session.commit()
            record_activity(
                session, actor_user_id=job.started_by, workspace_id=document.workspace_id,
                event_type="document_indexing_failed", entity_type="document", entity_id=document.id,
                description=f"Document indexing failed for {document.original_filename}.",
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
