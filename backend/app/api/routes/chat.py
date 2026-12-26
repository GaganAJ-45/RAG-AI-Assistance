"""Workspace-scoped grounded chat endpoints."""

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...database.connection import get_db
from ...models.user import User
from ...rag.embeddings.embedding_service import EmbeddingError
from ...rag.generation.rag_pipeline import (
    CitationValidationError,
    GeneratedAnswerValidationError,
    SearchDocumentError,
    SearchProviderError,
)
from ...rag.llm.llm_config import LLMConfigurationError
from ...rag.llm.llm_service import LLMProviderError, LLMRateLimitError
from ...rag.retrieval.retrieval_config import RetrievalValidationError
from ...rag.vector_store.chroma_client import ChromaConfigurationError
from ...schemas.chat import ChatRequest, ChatResponse, ChatSource, RetrievalMetadata
from ...services.conversation_service import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
)
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["chat"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


@router.post("/chat", response_model=ChatResponse)
def chat(
    workspace_id: int,
    payload: ChatRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
    http_request: Request,
) -> ChatResponse:
    """Retrieve authorized chunks and generate a validated grounded answer."""

    enforce_rate_limit(
        http_request, bucket="chat", limit=settings.expensive_operation_rate_limit_per_window
    )
    try:
        get_workspace_access(session, workspace_id=workspace_id, user_id=user.id)
        result = asyncio.run(
            ConversationService(session).chat(
                workspace_id=workspace_id,
                user_id=user.id,
                query=payload.query,
                top_k=payload.top_k,
                document_ids=payload.document_ids,
                conversation_id=payload.conversation_id,
            )
        )
        sources = [
            ChatSource(
                source_id=source.source_id,
                document_id=source.chunk.document_id,
                workspace_id=source.chunk.workspace_id,
                filename=source.chunk.filename,
                file_type=source.chunk.file_type,
                page_number=source.chunk.page_number,
                chunk_index=source.chunk.chunk_index,
                excerpt=source.chunk.text,
            )
            for source in result.answer.sources
        ]
        return ChatResponse(
            conversation_id=result.conversation.id,
            answer=result.answer.answer,
            status=result.answer.status,
            sources=sources,
            retrieval_metadata=RetrievalMetadata(
                total_retrieved=result.answer.total_retrieved
            ),
        )
    except WorkspaceNotFoundError:
        raise HTTPException(status_code=404, detail="Workspace not found.") from None
    except RetrievalValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except SearchDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except ConversationNotFoundError:
        raise HTTPException(status_code=404, detail="Conversation not found.") from None
    except ConversationValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except LLMRateLimitError:
        raise HTTPException(
            status_code=429,
            detail="The language model is temporarily rate limited. Please try again later.",
        ) from None
    except (EmbeddingError, LLMProviderError):
        raise HTTPException(
            status_code=502,
            detail="The Gemini service could not generate an answer.",
        ) from None
    except (CitationValidationError, GeneratedAnswerValidationError):
        raise HTTPException(
            status_code=502,
            detail="The generated answer could not be safely validated.",
        ) from None
    except ChromaConfigurationError:
        raise HTTPException(
            status_code=503,
            detail="The vector search store is not compatible with the configured embeddings.",
        ) from None
    except SearchProviderError:
        raise HTTPException(
            status_code=503, detail="Workspace retrieval is temporarily unavailable."
        ) from None
    except Exception:
        logger.exception("Unexpected workspace chat failure")
        raise HTTPException(
            status_code=500, detail="The chat request could not be completed."
        ) from None
