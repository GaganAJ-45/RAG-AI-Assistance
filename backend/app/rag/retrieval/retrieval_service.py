"""Authorized semantic search over indexed document chunks."""

from dataclasses import dataclass

from llama_index.core.schema import NodeWithScore
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.config import settings
from ...models.document import Document
from ...rag.embeddings.embedding_config import require_embedding_configuration
from ...rag.embeddings.embedding_service import EmbeddingError, GeminiEmbeddingService
from ...rag.vector_store.chroma_client import (
    ChromaConfigurationError,
    ChromaService,
    configured_chroma_service,
)
from .relevance import filter_relevant_nodes
from .retrieval_config import (
    validate_query,
    validate_relevance_threshold,
    validate_top_k,
)
from .retriever import create_retriever


class SearchDocumentError(Exception):
    """Raised when a requested document is not searchable in the workspace."""


class SearchProviderError(Exception):
    """Raised when embedding or vector storage fails during search."""


@dataclass(frozen=True)
class RetrievedChunk:
    """Safe search result data returned by the API layer."""

    chunk_id: str
    document_id: int
    workspace_id: int
    filename: str
    file_type: str
    chunk_index: int
    page_number: int | None
    text: str
    score: float | None


def _authorized_document_ids(
    session: Session, *, workspace_id: int, document_ids: list[int]
) -> list[int]:
    if not document_ids:
        raise SearchDocumentError("document_ids must contain at least one document ID.")
    records = list(
        session.scalars(
            select(Document).where(
                Document.workspace_id == workspace_id,
                Document.id.in_(document_ids),
                Document.indexing_status == "indexed",
            )
        ).all()
    )
    if len(records) != len(set(document_ids)):
        raise SearchDocumentError(
            "Every selected document must belong to the workspace and be indexed."
        )
    return [record.id for record in records]


def validate_document_selection(
    session: Session, *, workspace_id: int, document_ids: list[int]
) -> list[int]:
    """Validate selected documents before a conversation is persisted."""

    return _authorized_document_ids(
        session, workspace_id=workspace_id, document_ids=document_ids
    )


def _to_result(item: NodeWithScore, workspace_id: int) -> RetrievedChunk:
    metadata = item.node.metadata
    try:
        document_id = int(metadata["document_id"])
        item_workspace_id = int(metadata["workspace_id"])
        chunk_index = int(metadata["chunk_index"])
        filename = str(metadata.get("original_filename") or metadata["filename"])
        file_type = str(metadata["file_type"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SearchProviderError("A retrieved vector has invalid source metadata.") from exc
    if item_workspace_id != workspace_id:
        raise SearchProviderError("A retrieved vector crossed the workspace boundary.")
    page_number = metadata.get("page_number")
    return RetrievedChunk(
        chunk_id=item.node.node_id,
        document_id=document_id,
        workspace_id=item_workspace_id,
        filename=filename,
        file_type=file_type,
        chunk_index=chunk_index,
        page_number=int(page_number) if page_number is not None else None,
        text=item.node.get_content(),
        score=float(item.score) if item.score is not None else None,
    )


class SemanticRetrievalService:
    """Coordinate query embedding, LlamaIndex retrieval and relevance filtering."""

    def __init__(
        self,
        *,
        embedding_service: GeminiEmbeddingService | None = None,
        chroma_service: ChromaService | None = None,
    ) -> None:
        self.embedding_service = embedding_service or GeminiEmbeddingService()
        self.chroma_service = chroma_service or configured_chroma_service()

    def search(
        self,
        session: Session,
        *,
        workspace_id: int,
        query: str,
        top_k: int | None = None,
        document_ids: list[int] | None = None,
    ) -> list[RetrievedChunk]:
        """Search only indexed vectors belonging to the authorized workspace."""

        require_embedding_configuration()
        normalized_query = validate_query(query)
        validated_top_k = validate_top_k(top_k)
        validate_relevance_threshold(settings.retrieval_relevance_threshold)
        selected_ids = None
        if document_ids is not None:
            selected_ids = _authorized_document_ids(
                session, workspace_id=workspace_id, document_ids=document_ids
            )
        self.chroma_service.validate_compatibility()
        if self.chroma_service.collection.count() == 0:
            return []
        try:
            retriever = create_retriever(
                chroma_service=self.chroma_service,
                embedding_service=self.embedding_service,
                workspace_id=workspace_id,
                top_k=validated_top_k,
                document_ids=selected_ids,
            )
            nodes = retriever.retrieve(normalized_query)
            nodes = filter_relevant_nodes(
                nodes, settings.retrieval_relevance_threshold
            )
            return [_to_result(node, workspace_id) for node in nodes]
        except (EmbeddingError, ChromaConfigurationError, SearchProviderError):
            raise
        except Exception as exc:
            raise SearchProviderError(
                "Semantic search could not be completed."
            ) from exc
