"""Lazy, environment-backed configuration for the Gemini LLM."""

from functools import lru_cache

from google.genai.types import HttpOptions
from llama_index.llms.google_genai import GoogleGenAI

from ...core.config import ConfigurationError, settings


class LLMConfigurationError(ConfigurationError):
    """Raised when answer generation is not configured."""


def require_llm_configuration() -> None:
    """Validate LLM settings only when an answer is requested."""

    if not settings.google_api_key or not settings.google_api_key.strip():
        raise LLMConfigurationError(
            "Gemini answer generation is not configured. Set GOOGLE_API_KEY before chatting."
        )
    if not settings.gemini_llm_model.strip():
        raise LLMConfigurationError("GEMINI_LLM_MODEL must not be empty.")
    if not 0 <= settings.gemini_temperature <= 2:
        raise LLMConfigurationError("GEMINI_TEMPERATURE must be between 0 and 2.")
    if settings.gemini_max_output_tokens < 1:
        raise LLMConfigurationError(
            "GEMINI_MAX_OUTPUT_TOKENS must be greater than zero."
        )
    if settings.gemini_llm_timeout_seconds < 1:
        raise LLMConfigurationError(
            "GEMINI_LLM_TIMEOUT_SECONDS must be greater than zero."
        )


@lru_cache(maxsize=4)
def _create_cached_llm(
    model: str, temperature: float, max_output_tokens: int
) -> GoogleGenAI:
    """Reuse one LlamaIndex LLM instance per non-secret configuration."""

    return GoogleGenAI(
        model=model,
        api_key=settings.google_api_key,
        temperature=temperature,
        max_tokens=max_output_tokens,
        context_window=128_000,
        max_retries=2,
        http_options=HttpOptions(timeout=settings.gemini_llm_timeout_seconds * 1000),
    )


def create_llm() -> GoogleGenAI:
    """Create or reuse the configured GoogleGenAI integration."""

    require_llm_configuration()
    return _create_cached_llm(
        settings.gemini_llm_model,
        settings.gemini_temperature,
        settings.gemini_max_output_tokens,
    )
