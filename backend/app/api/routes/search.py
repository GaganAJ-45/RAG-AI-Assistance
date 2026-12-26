"""Workspace-scoped semantic search endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...database.connection import get_db
from ...models.user import User
from ...rag.embeddings.embedding_service import EmbeddingError
from ...rag.retrieval.retrieval_config import RetrievalValidationError
from ...rag.retrieval.retrieval_service import (
    SearchDocumentError,
    SearchProviderError,
    SemanticRetrievalService,
)
from ...rag.vector_store.chroma_client import ChromaConfigurationError
from ...schemas.search import SearchRequest, SearchResponse, SearchResult
from ...services.workspace_permission_service import (
    WorkspaceNotFoundError,
    get_workspace_access,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["search"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


@router.post("/search", response_model=SearchResponse)
def search(
    workspace_id: int,
    payload: SearchRequest,
    session: DatabaseSession,
    user: CurrentUser,
    _csrf: CsrfCheck,
    http_request: Request,
) -> SearchResponse:
    """Retrieve relevant indexed chunks from an authorized workspace."""

    enforce_rate_limit(
        http_request, bucket="search", limit=settings.expensive_operation_rate_limit_per_window
    )
    try:
        get_workspace_access(session, workspace_id=workspace_id, user_id=user.id)
        results = SemanticRetrievalService().search(
            session,
            workspace_id=workspace_id,
            query=payload.query,
            top_k=payload.top_k,
            document_ids=payload.document_ids,
        )
        return SearchResponse(
            query=payload.query.strip(),
            workspace_id=workspace_id,
            total_results=len(results),
            results=[SearchResult.model_validate(result) for result in results],
        )
    except WorkspaceNotFoundError:
        raise HTTPException(status_code=404, detail="Workspace not found.") from None
    except RetrievalValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except SearchDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except EmbeddingError:
        raise HTTPException(
            status_code=502, detail="The embedding provider could not process the query."
        ) from None
    except ChromaConfigurationError:
        raise HTTPException(
            status_code=503,
            detail="The vector search store is not compatible with the configured embeddings.",
        ) from None
    except SearchProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
