"""Construct authoritative LlamaIndex TextNodes from processed chunk JSON."""

import json

from llama_index.core.schema import TextNode

from ...models.document import Document
from ...services.document_processing.storage import get_chunks_artifact_path


class IndexingInputError(Exception):
    """Raised when processed chunk JSON is missing or inconsistent."""


def read_chunk_nodes(document: Document) -> list[TextNode]:
    """Read existing chunks without re-extracting or re-chunking the document."""

    if not document.processed_storage_path:
        raise IndexingInputError("The document has no processed chunk artifact.")
    path = get_chunks_artifact_path(document.processed_storage_path)
    if not path.is_file():
        raise IndexingInputError("The processed chunk artifact is unavailable.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IndexingInputError("The processed chunk artifact is invalid.") from exc
    if payload.get("document_id") != document.id or payload.get("workspace_id") != document.workspace_id:
        raise IndexingInputError("The processed chunk artifact does not match the document.")
    chunks = payload.get("chunks")
    if not isinstance(chunks, list) or not chunks:
        raise IndexingInputError("The processed chunk artifact contains no chunks.")
    if payload.get("chunk_count") != len(chunks):
        raise IndexingInputError("The processed chunk artifact has an invalid chunk count.")

    nodes: list[TextNode] = []
    for expected_index, chunk in enumerate(chunks):
        if not isinstance(chunk, dict):
            raise IndexingInputError("The processed chunk artifact contains invalid chunks.")
        text = chunk.get("text")
        index = chunk.get("chunk_index")
        chunk_id = chunk.get("chunk_id")
        if not isinstance(text, str) or not text.strip() or index != expected_index:
            raise IndexingInputError("The processed chunk artifact has invalid chunk text or order.")
        expected_id = f"doc_{document.id}_chunk_{expected_index:06d}"
        if chunk_id != expected_id:
            raise IndexingInputError("The processed chunk artifact has invalid chunk identifiers.")
        metadata = {
            "document_id": document.id,
            "workspace_id": document.workspace_id,
            "owner_user_id": document.uploaded_by,
            "filename": document.original_filename,
            "original_filename": document.original_filename,
            "file_type": document.file_type,
            "chunk_index": expected_index,
        }
        source_metadata = chunk.get("metadata", {})
        if isinstance(source_metadata, dict):
            for key, value in source_metadata.items():
                if key in metadata or value is None:
                    continue
                if isinstance(value, (str, int, float, bool)):
                    metadata[key] = value
        nodes.append(TextNode(id_=expected_id, text=text, metadata=metadata))
    return nodes
