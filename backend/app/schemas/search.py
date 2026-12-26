"""Semantic search request and response contracts."""

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    """Natural-language search input scoped to one workspace."""

    query: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=10)
    document_ids: list[int] | None = Field(default=None, max_length=100)


class SearchResult(BaseModel):
    """One authorized retrieved chunk."""

    model_config = ConfigDict(from_attributes=True)

    chunk_id: str
    document_id: int
    workspace_id: int
    filename: str
    file_type: str
    page_number: int | None = None
    chunk_index: int
    text: str
    score: float | None = Field(
        default=None,
        description="LlamaIndex similarity score derived from Chroma cosine distance; not a probability.",
    )


class SearchResponse(BaseModel):
    """Workspace-scoped semantic search results."""

    query: str
    workspace_id: int
    total_results: int
    results: list[SearchResult]
