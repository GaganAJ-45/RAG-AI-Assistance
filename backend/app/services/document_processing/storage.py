"""Private, atomic storage for processed chunk JSON artifacts."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

from ...core.config import get_processed_root, settings
from ..blob_storage import BlobStorageError, get_blob_storage
from .chunking import ProcessedChunk


def processed_relative_path(workspace_id: int, document_id: int) -> str:
    """Return the only supported relative artifact location for a document."""

    return f"workspaces/{workspace_id}/{document_id}/chunks.json"


def _safe_processed_path(relative_path: str) -> Path:
    root = get_processed_root()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("The processed artifact path is invalid.") from exc
    return candidate


def read_chunks_artifact(relative_path: str) -> str:
    """Read a private artifact and immediately discard any remote download."""

    local_path = _safe_processed_path(relative_path)
    storage = get_blob_storage("processed")
    if not storage.remote:
        return local_path.read_text(encoding="utf-8")
    try:
        downloaded = storage.materialize(relative_path, get_processed_root() / ".cache")
    except BlobStorageError as exc:
        raise ValueError("The processed artifact is unavailable.") from exc
    try:
        return downloaded.read_text(encoding="utf-8")
    finally:
        downloaded.unlink(missing_ok=True)


def write_chunks_artifact(
    *,
    workspace_id: int,
    document_id: int,
    original_filename: str,
    file_type: str,
    character_count: int,
    chunks: list[ProcessedChunk],
) -> str:
    """Write a complete JSON artifact atomically and return its relative path."""

    relative_path = processed_relative_path(workspace_id, document_id)
    target = _safe_processed_path(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "document_id": document_id,
        "workspace_id": workspace_id,
        "original_filename": original_filename,
        "file_type": file_type,
        "processing_config": {
            "chunk_size_tokens": settings.chunk_size_tokens,
            "chunk_overlap_tokens": settings.chunk_overlap_tokens,
        },
        "extracted_character_count": character_count,
        "chunk_count": len(chunks),
        "chunks": [
            {
                "chunk_id": chunk.chunk_id,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "metadata": chunk.metadata,
            }
            for chunk in chunks
        ],
    }
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".chunks-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        storage = get_blob_storage("processed")
        if storage.remote:
            storage.put_file(temporary_path, relative_path)
        else:
            os.replace(temporary_path, target)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return relative_path


def remove_chunks_artifact(relative_path: str | None) -> None:
    """Remove a processed artifact only after validating its private path."""

    if relative_path:
        storage = get_blob_storage("processed")
        if storage.remote:
            storage.delete(relative_path)
            cache = get_processed_root() / ".cache"
            prefix = f".download-{hashlib.sha256(relative_path.encode()).hexdigest()}-"
            for cached in cache.glob(f"{prefix}*.tmp"):
                cached.unlink(missing_ok=True)
        else:
            _safe_processed_path(relative_path).unlink(missing_ok=True)
