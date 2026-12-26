"""Coordinate authorized retrieval, bounded context and Gemini answer generation."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ...core.config import settings
from ..embeddings.embedding_service import EmbeddingError
from ..llm.llm_service import GeminiLLMService
from ..llm.prompts import build_rag_prompt
from ..retrieval.retrieval_service import (
    RetrievedChunk,
    SearchDocumentError,
    SearchProviderError,
    SemanticRetrievalService,
)
from .context_builder import BuiltContext, ContextSource, build_context
from .response_validator import (
    CitationValidationError,
    GeneratedAnswerValidationError,
    is_abstention,
    validate_generated_answer,
)


@dataclass(frozen=True)
class RAGAnswer:
    """Final answer data safe for the API response layer."""

    answer: str
    status: str
    sources: tuple[ContextSource, ...]
    total_retrieved: int


class RAGPipeline:
    """Answer questions using only retrieved chunks from one authorized workspace."""

    def __init__(
        self,
        *,
        retrieval_service: SemanticRetrievalService | None = None,
        llm_service: GeminiLLMService | None = None,
    ) -> None:
        self.retrieval_service = retrieval_service or SemanticRetrievalService()
        self.llm_service = llm_service or GeminiLLMService()

    @staticmethod
    def _history(history: list[tuple[str, str]] | None) -> list[tuple[str, str]]:
        if not history:
            return []
        bounded: list[tuple[str, str]] = []
        total = 0
        for role, content in history[-settings.rag_max_history_turns :]:
            if role not in {"user", "assistant"}:
                continue
            clean = content.strip()
            if not clean:
                continue
            remaining = settings.rag_max_history_characters - total
            if remaining <= 0:
                break
            clean = clean[:remaining]
            bounded.append((role, clean))
            total += len(clean)
        return bounded

    @staticmethod
    def _answer_sources(
        context: BuiltContext, cited_source_ids: tuple[str, ...]
    ) -> tuple[ContextSource, ...]:
        if not cited_source_ids:
            return ()
        cited = set(cited_source_ids)
        return tuple(source for source in context.sources if source.source_id in cited)

    async def answer(
        self,
        session: Session,
        *,
        workspace_id: int,
        query: str,
        top_k: int | None = None,
        document_ids: list[int] | None = None,
        history: list[tuple[str, str]] | None = None,
    ) -> RAGAnswer:
        """Retrieve first, skip generation when unsupported, then validate citations."""

        chunks = self.retrieval_service.search(
            session,
            workspace_id=workspace_id,
            query=query,
            top_k=top_k,
            document_ids=document_ids,
        )
        if not chunks:
            return RAGAnswer(
                answer=settings.rag_no_answer_message,
                status="no_relevant_documents",
                sources=(),
                total_retrieved=0,
            )

        context = build_context(chunks)
        if not context.sources:
            return RAGAnswer(
                answer=settings.rag_no_answer_message,
                status="insufficient_context",
                sources=(),
                total_retrieved=len(chunks),
            )
        prompt = build_rag_prompt(
            question=query.strip(),
            context=context.text,
            no_answer_message=settings.rag_no_answer_message,
            history=self._history(history),
        )
        generated = await self.llm_service.generate(prompt)
        validated = validate_generated_answer(generated, context.sources)
        if is_abstention(validated.text):
            return RAGAnswer(
                answer=settings.rag_no_answer_message,
                status="insufficient_context",
                sources=(),
                total_retrieved=len(chunks),
            )
        return RAGAnswer(
            answer=validated.text,
            status="answered",
            sources=self._answer_sources(context, validated.cited_source_ids),
            total_retrieved=len(chunks),
        )


__all__ = [
    "CitationValidationError",
    "EmbeddingError",
    "GeneratedAnswerValidationError",
    "RAGAnswer",
    "RAGPipeline",
    "RetrievedChunk",
    "SearchDocumentError",
    "SearchProviderError",
]
