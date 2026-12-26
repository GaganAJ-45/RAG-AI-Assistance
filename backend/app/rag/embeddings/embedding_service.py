"""Batch Gemini embedding generation with response validation."""

from dataclasses import dataclass
from typing import Protocol

from ...core.config import settings
from .embedding_config import create_embedding_model


class EmbeddingModel(Protocol):
    def get_text_embedding_batch(
        self, texts: list[str], show_progress: bool = False
    ) -> list[list[float]]: ...


class EmbeddingError(Exception):
    """Safe boundary for provider and malformed embedding responses."""

    code = "embedding_failed"


class EmbeddingResponseError(EmbeddingError):
    """Raised when the provider returns an unusable embedding result."""

    code = "invalid_embedding_response"


class EmbeddingProviderError(EmbeddingError):
    """Raised for provider, credential, quota or timeout failures."""

    code = "embedding_provider_error"


@dataclass(frozen=True)
class EmbeddingBatchResult:
    """Validated embeddings and their single collection dimension."""

    embeddings: list[list[float]]
    dimensions: int


class GeminiEmbeddingService:
    """Generate document embeddings in bounded batches."""

    def __init__(self, embedding_model: EmbeddingModel | None = None) -> None:
        self._embedding_model = embedding_model

    @property
    def model_name(self) -> str:
        return settings.gemini_embedding_model

    def _model(self) -> EmbeddingModel:
        if self._embedding_model is None:
            self._embedding_model = create_embedding_model()
        return self._embedding_model

    def embed_texts(self, texts: list[str]) -> EmbeddingBatchResult:
        """Generate all embeddings or fail the entire indexing attempt."""

        if not texts or any(not text.strip() for text in texts):
            raise EmbeddingResponseError("Every indexed chunk must contain text.")
        embeddings: list[list[float]] = []
        batch_size = settings.embedding_batch_size
        try:
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                result = self._model().get_text_embedding_batch(
                    batch, show_progress=False
                )
                if len(result) != len(batch):
                    raise EmbeddingResponseError(
                        "The embedding provider returned an unexpected batch size."
                    )
                embeddings.extend(result)
        except EmbeddingError:
            raise
        except Exception as exc:  # provider libraries expose several exception types
            raise EmbeddingProviderError(
                "Gemini embedding generation failed. Check credentials, quota and connectivity."
            ) from exc

        dimensions = self._validate_embeddings(embeddings)
        configured_dimensions = settings.gemini_embedding_dimensions
        if configured_dimensions is not None and dimensions != configured_dimensions:
            raise EmbeddingResponseError(
                "The embedding provider returned dimensions different from configuration."
            )
        return EmbeddingBatchResult(embeddings=embeddings, dimensions=dimensions)

    def embed_query(self, query: str) -> list[float]:
        """Generate one query vector using the provider's retrieval-query task."""

        if not query.strip():
            raise EmbeddingResponseError("A search query is required.")
        try:
            embedding = self._model().get_query_embedding(query)
        except EmbeddingError:
            raise
        except Exception as exc:  # provider libraries expose several exception types
            raise EmbeddingProviderError(
                "Gemini query embedding failed. Check credentials, quota and connectivity."
            ) from exc
        dimensions = self._validate_embeddings([embedding])
        if (
            settings.gemini_embedding_dimensions is not None
            and dimensions != settings.gemini_embedding_dimensions
        ):
            raise EmbeddingResponseError(
                "The query embedding dimensions differ from document embeddings."
            )
        return embedding

    @staticmethod
    def _validate_embeddings(embeddings: list[list[float]]) -> int:
        if not embeddings or not embeddings[0]:
            raise EmbeddingResponseError("The embedding provider returned empty vectors.")
        dimensions = len(embeddings[0])
        for embedding in embeddings:
            if len(embedding) != dimensions or any(not isinstance(value, (int, float)) for value in embedding):
                raise EmbeddingResponseError(
                    "The embedding provider returned inconsistent vector dimensions."
                )
        return dimensions
