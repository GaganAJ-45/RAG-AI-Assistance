"""Application-side validation for generated answer citations and abstention."""

import re
from dataclasses import dataclass

from ...core.config import settings
from .context_builder import ContextSource

CITATION_PATTERN = re.compile(r"\[(S\d+)\]")


class CitationValidationError(Exception):
    """Raised when the model cites a source not supplied for this request."""


class GeneratedAnswerValidationError(Exception):
    """Raised when the model response is empty or otherwise unusable."""


@dataclass(frozen=True)
class ValidatedAnswer:
    """Validated text and the source IDs explicitly cited by the model."""

    text: str
    cited_source_ids: tuple[str, ...]


def validate_generated_answer(
    answer: str, sources: tuple[ContextSource, ...]
) -> ValidatedAnswer:
    """Reject unknown citations and preserve only application-owned source IDs."""

    normalized = answer.strip()
    if not normalized:
        raise GeneratedAnswerValidationError("The generated answer was empty.")
    allowed = {source.source_id for source in sources}
    cited = tuple(dict.fromkeys(CITATION_PATTERN.findall(normalized)))
    unknown = sorted(set(cited) - allowed)
    if unknown:
        raise CitationValidationError(
            "The generated answer contained an unknown source reference."
        )
    return ValidatedAnswer(text=normalized, cited_source_ids=cited)


def is_abstention(answer: str) -> bool:
    """Recognize the configured no-answer response without inventing citations."""

    normalized = answer.strip().casefold()
    configured = settings.rag_no_answer_message.strip().casefold()
    if normalized == configured:
        return True
    return not CITATION_PATTERN.search(answer) and any(
        phrase in normalized
        for phrase in (
            "not enough information",
            "could not find enough information",
            "insufficient information",
            "cannot answer from the provided context",
        )
    )
