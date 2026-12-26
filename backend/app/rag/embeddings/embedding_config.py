"""Central Gemini embedding configuration and lazy model construction."""

from google.genai.types import EmbedContentConfig
from llama_index.embeddings.google_genai import GoogleGenAIEmbedding

from ...core.config import ConfigurationError, settings


def require_embedding_configuration() -> None:
    """Validate provider configuration only when indexing is requested."""

    if not settings.google_api_key or not settings.google_api_key.strip():
        raise ConfigurationError(
            "Gemini embeddings are not configured. Set GOOGLE_API_KEY before indexing."
        )
    if not settings.gemini_embedding_model.strip():
        raise ConfigurationError("GEMINI_EMBEDDING_MODEL must not be empty.")
    if settings.embedding_batch_size < 1:
        raise ConfigurationError("EMBEDDING_BATCH_SIZE must be greater than zero.")
    if settings.gemini_embedding_dimensions is not None and settings.gemini_embedding_dimensions < 1:
        raise ConfigurationError("GEMINI_EMBEDDING_DIMENSIONS must be greater than zero.")


def create_embedding_model() -> GoogleGenAIEmbedding:
    """Construct the current LlamaIndex Google GenAI embedding integration."""

    require_embedding_configuration()
    embedding_config = None
    if settings.gemini_embedding_dimensions is not None:
        embedding_config = EmbedContentConfig(
            output_dimensionality=settings.gemini_embedding_dimensions
        )
    return GoogleGenAIEmbedding(
        model_name=settings.gemini_embedding_model,
        api_key=settings.google_api_key,
        embedding_config=embedding_config,
        embed_batch_size=settings.embedding_batch_size,
        retries=3,
        timeout=60,
        retry_min_seconds=1,
        retry_max_seconds=8,
    )
