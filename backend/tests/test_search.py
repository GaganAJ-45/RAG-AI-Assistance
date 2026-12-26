"""Workspace-isolated semantic retrieval tests with mocked Gemini embeddings."""

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import search as search_routes
from backend.app.core.config import settings
from backend.app.models.document import Document
from backend.app.rag.embeddings.embedding_service import GeminiEmbeddingService
from backend.app.rag.indexing.indexing_service import (
    process_indexing_job,
    queue_indexing,
)
from backend.app.rag.retrieval.retrieval_service import (
    SearchDocumentError,
    SemanticRetrievalService,
)
from backend.app.rag.vector_store.chroma_client import ChromaService
from backend.tests.test_documents import (
    csrf_headers,
    make_workspace,
    register_and_login,
    upload,
)

pytest_plugins = ("backend.tests.test_documents",)


class QueryAwareEmbeddingModel:
    """Map policy and unrelated content to deterministic test vectors."""

    @staticmethod
    def _vector(text: str) -> list[float]:
        return [1.0, 0.0, 0.0] if "return" in text.lower() else [0.0, 1.0, 0.0]

    def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False):
        return [self._vector(text) for text in texts]

    def get_query_embedding(self, query: str):
        return self._vector(query)


def process_text(client: TestClient, workspace_id: int, document_id: int):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/process",
        headers=csrf_headers(client),
    )


def index_document(
    client: TestClient,
    workspace_id: int,
    content: bytes,
    session_factory,
    embedding_service: GeminiEmbeddingService,
    chroma_service: ChromaService,
) -> int:
    created = upload(client, workspace_id, "source.txt", content)
    assert created.status_code == 201
    document_id = created.json()["id"]
    assert process_text(client, workspace_id, document_id).status_code == 202
    with session_factory() as session:
        document = session.get(Document, document_id)
        job = queue_indexing(session, document=document, user_id=document.uploaded_by)
        process_indexing_job(
            job.id,
            session_factory,
            embedding_service=embedding_service,
            chroma_service=chroma_service,
        )
    return document_id


def test_retrieval_applies_workspace_filter_and_returns_source_metadata(
    document_context, monkeypatch
) -> None:
    owner, _, session_factory, upload_root = document_context
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_embedding_dimensions", 3)
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    monkeypatch.setattr(settings, "processed_storage_root", str(upload_root.parent / "processed"))
    chroma = ChromaService(
        persist_directory=upload_root.parent / "chroma",
        collection_name="knowledge_chunks_v1",
        embedding_model_name=settings.gemini_embedding_model,
        configured_dimensions=3,
    )
    embedding_service = GeminiEmbeddingService(QueryAwareEmbeddingModel())
    register_and_login(owner, "search-owner@example.com", "Search Owner")
    workspace_a = make_workspace(owner, "Policy Workspace")
    workspace_b = make_workspace(owner, "Other Workspace")
    document_a = index_document(
        owner,
        workspace_a["id"],
        b"The return policy allows returns within thirty days.",
        session_factory,
        embedding_service,
        chroma,
    )
    document_b = index_document(
        owner,
        workspace_b["id"],
        b"Salary reviews happen every year.",
        session_factory,
        embedding_service,
        chroma,
    )
    service = SemanticRetrievalService(
        embedding_service=embedding_service, chroma_service=chroma
    )

    with session_factory() as session:
        results_a = service.search(
            session,
            workspace_id=workspace_a["id"],
            query="What is the return policy?",
            top_k=5,
        )
        results_b = service.search(
            session,
            workspace_id=workspace_b["id"],
            query="What is the return policy?",
            top_k=5,
        )
        selected_results = service.search(
            session,
            workspace_id=workspace_b["id"],
            query="return policy",
            document_ids=[document_b],
        )
        with pytest.raises(SearchDocumentError):
            service.search(
                session,
                workspace_id=workspace_a["id"],
                query="return policy",
                document_ids=[document_b],
            )

    assert [result.document_id for result in results_a] == [document_a]
    assert [result.document_id for result in results_b] == [document_b]
    assert [result.document_id for result in selected_results] == [document_b]
    assert results_a[0].workspace_id == workspace_a["id"]
    assert results_a[0].filename == "source.txt"
    assert results_a[0].chunk_index == 0
    assert results_a[0].text.startswith("The return policy")
    assert results_a[0].score is not None

    monkeypatch.setattr(search_routes, "SemanticRetrievalService", lambda: service)
    response = owner.post(
        f"/api/v1/workspaces/{workspace_a['id']}/search",
        json={"query": "return policy", "top_k": 1},
        headers=csrf_headers(owner),
    )
    assert response.status_code == 200
    assert response.json()["total_results"] == 1
    assert response.json()["results"][0]["document_id"] == document_a


def test_search_auth_validation_and_empty_results(document_context, monkeypatch) -> None:
    owner, member, _, upload_root = document_context
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_embedding_dimensions", 3)
    monkeypatch.setattr(settings, "processed_storage_root", str(upload_root.parent / "processed"))
    monkeypatch.setattr(settings, "chroma_persist_directory", str(upload_root.parent / "chroma"))
    register_and_login(owner, "search-auth-owner@example.com", "Search Owner")
    workspace = make_workspace(owner)

    response = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/search",
        json={"query": "   "},
        headers=csrf_headers(owner),
    )
    assert response.status_code == 422

    unauthenticated = member.post(
        f"/api/v1/workspaces/{workspace['id']}/search",
        json={"query": "return policy"},
        headers=csrf_headers(member),
    )
    assert unauthenticated.status_code == 401
