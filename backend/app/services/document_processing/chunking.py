"""LlamaIndex document and sentence chunk construction."""

from dataclasses import dataclass

from llama_index.core import Document as LlamaDocument
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import MetadataMode

from ...core.config import settings
from .extraction import ExtractedDocument


@dataclass(frozen=True)
class ProcessedChunk:
    """A serializable chunk ready for private artifact storage."""

    chunk_id: str
    chunk_index: int
    text: str
    metadata: dict[str, int | str | None]


def build_chunks(
    extracted: ExtractedDocument,
    *,
    document_id: int,
    workspace_id: int,
    owner_user_id: int,
    original_filename: str,
    file_type: str,
) -> list[ProcessedChunk]:
    """Create metadata-preserving LlamaIndex sentence chunks without embeddings."""

    if settings.chunk_size_tokens <= 0:
        raise ValueError("CHUNK_SIZE_TOKENS must be greater than zero.")
    if not 0 <= settings.chunk_overlap_tokens < settings.chunk_size_tokens:
        raise ValueError("CHUNK_OVERLAP_TOKENS must be smaller than CHUNK_SIZE_TOKENS.")

    documents = [
        LlamaDocument(
            text=segment.text,
            metadata={
                "document_id": document_id,
                "workspace_id": workspace_id,
                "owner_user_id": owner_user_id,
                "original_filename": original_filename,
                "file_type": file_type,
                **segment.metadata,
            },
        )
        for segment in extracted.segments
    ]
    splitter = SentenceSplitter(
        chunk_size=settings.chunk_size_tokens,
        chunk_overlap=settings.chunk_overlap_tokens,
    )
    nodes = splitter.get_nodes_from_documents(documents, show_progress=False)
    chunks: list[ProcessedChunk] = []
    for index, node in enumerate(nodes):
        text = node.get_content(metadata_mode=MetadataMode.NONE).strip()
        if not text:
            continue
        metadata = {
            "document_id": document_id,
            "workspace_id": workspace_id,
            "owner_user_id": owner_user_id,
            "original_filename": original_filename,
            "file_type": file_type,
            **node.metadata,
        }
        chunks.append(
            ProcessedChunk(
                chunk_id=f"doc_{document_id}_chunk_{len(chunks):06d}",
                chunk_index=len(chunks),
                text=text,
                metadata=metadata,
            )
        )
    if not chunks:
        raise ValueError("No text chunks were generated from the document.")
    return chunks
