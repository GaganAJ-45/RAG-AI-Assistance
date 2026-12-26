"""Bounded context construction with application-owned source identifiers."""

from dataclasses import dataclass

from ...core.config import settings
from ..retrieval.retrieval_service import RetrievedChunk


class ContextConfigurationError(Exception):
    """Raised when context limits are invalid."""


@dataclass(frozen=True)
class ContextSource:
    """A retrieved result mapped to one application-generated source ID."""

    source_id: str
    chunk: RetrievedChunk


@dataclass(frozen=True)
class BuiltContext:
    """The bounded prompt context and its traceable source mapping."""

    text: str
    sources: tuple[ContextSource, ...]


def _validate_limits() -> None:
    if settings.rag_max_context_chunks < 1:
        raise ContextConfigurationError(
            "RAG_MAX_CONTEXT_CHUNKS must be greater than zero."
        )
    if settings.rag_max_context_characters < 1:
        raise ContextConfigurationError(
            "RAG_MAX_CONTEXT_CHARACTERS must be greater than zero."
        )


def _source_block(source_id: str, chunk: RetrievedChunk) -> str:
    page = str(chunk.page_number) if chunk.page_number is not None else "unavailable"
    return (
        f"[{source_id}]\n"
        f"Document: {chunk.filename}\n"
        f"Page: {page}\n"
        f"Chunk: {chunk.chunk_index}\n"
        f"Content:\n{chunk.text.strip()}"
    )


def build_context(chunks: list[RetrievedChunk]) -> BuiltContext:
    """Deduplicate and bound retrieved chunks before they reach Gemini."""

    _validate_limits()
    blocks: list[str] = []
    sources: list[ContextSource] = []
    seen: set[tuple[int, int, str]] = set()
    total_characters = 0

    for chunk in chunks:
        key = (chunk.document_id, chunk.chunk_index, chunk.text)
        if key in seen:
            continue
        if len(sources) >= settings.rag_max_context_chunks:
            break
        source = ContextSource(source_id=f"S{len(sources) + 1}", chunk=chunk)
        block = _source_block(source.source_id, chunk)
        separator = 2 if blocks else 0
        remaining = settings.rag_max_context_characters - total_characters - separator
        if remaining <= 0:
            break
        if len(block) > remaining:
            prefix = block.rsplit("Content:\n", 1)[0] + "Content:\n"
            content_budget = remaining - len(prefix)
            if content_budget <= 0:
                break
            block = prefix + chunk.text.strip()[:content_budget]
        seen.add(key)
        blocks.append(block)
        sources.append(source)
        total_characters += separator + len(block)

    return BuiltContext(text="\n\n".join(blocks), sources=tuple(sources))
