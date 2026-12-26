"""Document request and response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .workspace import UserSummary

DocumentType = Literal["PDF", "DOCX", "TXT"]
DocumentStatus = Literal["uploaded", "processing", "chunked", "failed"]
IndexingStatus = Literal["pending", "indexing", "indexed", "failed"]


class DocumentResponse(BaseModel):
    """Document metadata safe to expose to authorized workspace members."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    original_filename: str
    file_type: DocumentType
    mime_type: str
    file_size: int
    uploader: UserSummary
    status: DocumentStatus
    extracted_character_count: int | None = None
    total_chunks: int | None = None
    processed_at: datetime | None = None
    processing_error: str | None = None
    indexing_status: IndexingStatus
    indexed_chunk_count: int | None = None
    embedding_model_name: str | None = None
    embedding_dimensions: int | None = None
    indexed_at: datetime | None = None
    indexing_error: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    """Paginated document metadata."""

    items: list[DocumentResponse]
    limit: int
    offset: int
    total: int


class UploadResult(DocumentResponse):
    """Upload response with an explicit processing-stage message."""

    processing_message: str = "Uploaded — awaiting processing."


ProcessingJobStatus = Literal["processing", "chunked", "failed"]


class ProcessingJobResponse(BaseModel):
    """Safe status information for one processing attempt."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    attempt_number: int
    status: ProcessingJobStatus
    current_stage: str
    total_chunks: int | None = None
    extracted_character_count: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class ProcessingStatusResponse(BaseModel):
    """Current document processing status and the latest attempt."""

    document_id: int
    document_status: DocumentStatus
    current_stage: str | None = None
    total_chunks: int | None = None
    extracted_character_count: int | None = None
    processed_at: datetime | None = None
    processing_error: str | None = None
    latest_job: ProcessingJobResponse | None = None


class IndexingJobResponse(BaseModel):
    """Safe status information for one vector indexing attempt."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    workspace_id: int
    attempt_number: int
    status: Literal["indexing", "indexed", "failed"]
    current_stage: str
    total_chunks: int | None = None
    indexed_chunks: int | None = None
    embedding_model_name: str | None = None
    embedding_dimensions: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class IndexingStatusResponse(BaseModel):
    """Current vector indexing status and the latest attempt."""

    document_id: int
    indexing_status: IndexingStatus
    current_stage: str | None = None
    total_chunks: int | None = None
    indexed_chunks: int | None = None
    embedding_model_name: str | None = None
    embedding_dimensions: int | None = None
    indexed_at: datetime | None = None
    indexing_error: str | None = None
    latest_job: IndexingJobResponse | None = None
