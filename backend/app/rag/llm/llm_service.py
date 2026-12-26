"""Safe asynchronous answer generation through LlamaIndex GoogleGenAI."""

from typing import Any, Protocol

from .llm_config import LLMConfigurationError, create_llm


class LLMError(Exception):
    """Base error for safe language-model failures."""


class LLMProviderError(LLMError):
    """Raised for provider, authentication, model and network failures."""


class LLMRateLimitError(LLMProviderError):
    """Raised when the provider rejects a request due to rate limits or quota."""


class LLMEmptyResponseError(LLMProviderError):
    """Raised when Gemini returns no usable answer text."""


class AsyncCompletionModel(Protocol):
    async def acomplete(self, prompt: str) -> Any: ...


def _is_rate_limit_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        marker in message
        for marker in ("429", "rate limit", "rate_limit", "quota", "resource exhausted")
    )


def _is_model_configuration_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        marker in message
        for marker in (
            "model not found",
            "model_not_found",
            "model is unavailable",
            "unsupported model",
            "404 not found",
        )
    )


class GeminiLLMService:
    """Generate answers without initializing Gemini during application startup."""

    def __init__(self, llm: AsyncCompletionModel | None = None) -> None:
        self._llm = llm

    def _model(self) -> AsyncCompletionModel:
        if self._llm is None:
            self._llm = create_llm()
        return self._llm

    async def generate(self, prompt: str) -> str:
        """Call Gemini asynchronously and return only non-empty answer text."""

        try:
            response = await self._model().acomplete(prompt)
        except LLMConfigurationError:
            raise
        except LLMError:
            raise
        except Exception as exc:
            if _is_rate_limit_error(exc):
                raise LLMRateLimitError(
                    "The Gemini service is temporarily rate limited. Please try again later."
                ) from exc
            if _is_model_configuration_error(exc):
                raise LLMConfigurationError(
                    "The configured Gemini LLM model is unavailable. Check GEMINI_LLM_MODEL."
                ) from exc
            raise LLMProviderError(
                "Gemini could not generate an answer. Check the model, credentials and connectivity."
            ) from exc
        answer = str(getattr(response, "text", response) or "").strip()
        if not answer:
            raise LLMEmptyResponseError("Gemini returned an empty answer.")
        return answer
