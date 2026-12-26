"""Chat request and grounded answer response contracts."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Workspace-scoped chat input."""

    query: str = Field(min_length=1, max_length=1000)
    top_k: int | None = Field(default=None, ge=1, le=10)
    document_ids: list[int] | None = Field(default=None, max_length=100)
    conversation_id: int | None = Field(default=None, ge=1)


class ChatSource(BaseModel):
    """Source metadata derived from an actual retrieved chunk."""

    source_id: str
    document_id: int
    workspace_id: int
    filename: str
    file_type: str
    page_number: int | None = None
    chunk_index: int
    excerpt: str


class RetrievalMetadata(BaseModel):
    """Non-sensitive retrieval diagnostics returned to the browser."""

    total_retrieved: int


class ChatResponse(BaseModel):
    """Grounded answer with explicit status and traceable sources."""

    conversation_id: int
    answer: str
    status: Literal[
        "answered",
        "insufficient_context",
        "no_relevant_documents",
        "generation_failed",
    ]
    sources: list[ChatSource]
    retrieval_metadata: RetrievalMetadata
