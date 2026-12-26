"""LlamaIndex retriever construction for the shared Chroma collection."""

from typing import Any

from llama_index.core import VectorStoreIndex
from llama_index.core.base.embeddings.base import Embedding
from llama_index.core.embeddings import BaseEmbedding
from llama_index.core.vector_stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
)
from pydantic import PrivateAttr

from ..embeddings.embedding_service import GeminiEmbeddingService
from ..vector_store.chroma_client import ChromaService


class GeminiQueryEmbeddingAdapter(BaseEmbedding):
    """Expose the existing Gemini service through LlamaIndex's embedding contract."""

    _service: GeminiEmbeddingService = PrivateAttr()

    def __init__(self, service: GeminiEmbeddingService) -> None:
        super().__init__(model_name=service.model_name, embed_batch_size=1)
        self._service = service

    def _get_query_embedding(self, query: str) -> Embedding:
        return self._service.embed_query(query)

    async def _aget_query_embedding(self, query: str) -> Embedding:
        return self._get_query_embedding(query)

    def _get_text_embedding(self, text: str) -> Embedding:
        return self._service.embed_texts([text]).embeddings[0]

    def _get_text_embeddings(self, texts: list[str]) -> list[Embedding]:
        return self._service.embed_texts(texts).embeddings


def create_retriever(
    *,
    chroma_service: ChromaService,
    embedding_service: GeminiEmbeddingService,
    workspace_id: int,
    top_k: int,
    document_ids: list[int] | None,
) -> Any:
    """Build a LlamaIndex retriever with mandatory workspace filtering."""

    filters = [
        MetadataFilter(
            key="workspace_id", value=workspace_id, operator=FilterOperator.EQ
        )
    ]
    if document_ids:
        filters.append(
            MetadataFilter(
                key="document_id", value=document_ids, operator=FilterOperator.IN
            )
        )
    index = VectorStoreIndex.from_vector_store(
        chroma_service.vector_store,
        embed_model=GeminiQueryEmbeddingAdapter(embedding_service),
    )
    return index.as_retriever(
        similarity_top_k=top_k,
        filters=MetadataFilters(filters=filters),
    )
