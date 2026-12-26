"""Central retrieval limits and query validation."""

from ...core.config import settings


class RetrievalValidationError(Exception):
    """Raised for invalid search input."""


def validate_query(query: str) -> str:
    """Normalize and validate a user query without changing its meaning."""

    normalized = query.strip()
    if not normalized:
        raise RetrievalValidationError("A search query is required.")
    if len(normalized) > settings.search_max_query_length:
        raise RetrievalValidationError(
            f"Search queries must be {settings.search_max_query_length} characters or fewer."
        )
    return normalized


def validate_top_k(top_k: int | None) -> int:
    """Apply configured Top-K defaults and bounds."""

    value = settings.default_top_k if top_k is None else top_k
    if value < 1 or value > settings.max_top_k:
        raise RetrievalValidationError(
            f"top_k must be between 1 and {settings.max_top_k}."
        )
    return value


def validate_relevance_threshold(threshold: float | None) -> None:
    """Validate optional LlamaIndex similarity-score threshold configuration."""

    if threshold is not None and not 0 <= threshold <= 1:
        raise RetrievalValidationError(
            "RETRIEVAL_RELEVANCE_THRESHOLD must be between 0 and 1."
        )
