"""Deterministic end-to-end workflow using local storage and mocked Gemini calls."""

from io import BytesIO

import pymupdf
from docx import Document as DocxDocument

from backend.app.core.config import settings
from backend.app.models.document import Document
from backend.app.rag.embeddings.embedding_service import GeminiEmbeddingService
from backend.app.rag.generation.context_builder import build_context
from backend.app.rag.generation.rag_pipeline import RAGAnswer
from backend.app.rag.indexing.indexing_service import (
    process_indexing_job,
    queue_indexing,
)
from backend.app.rag.retrieval.retrieval_service import SemanticRetrievalService
from backend.app.rag.vector_store.chroma_client import ChromaService
from backend.app.services import conversation_service
from backend.tests.test_documents import (
    csrf_headers,
    make_workspace,
    register_and_login,
    upload,
)

pytest_plugins = ("backend.tests.test_documents",)


class DeterministicEmbeddingModel:
    def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False):
        return [[1.0, 0.0, float(len(text))] for text in texts]

    def get_query_embedding(self, query: str):
        return [1.0, 0.0, float(len(query))]


def pdf_bytes() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Returns are accepted within thirty days.")
    content = document.tobytes()
    document.close()
    return content


def docx_bytes() -> bytes:
    document = DocxDocument()
    document.add_paragraph("Warranty coverage lasts for two years.")
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_full_workspace_document_search_chat_and_cleanup(
    document_context, monkeypatch
) -> None:
    owner, _, session_factory, upload_root = document_context
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_embedding_dimensions", 3)
    monkeypatch.setattr(settings, "processed_storage_root", str(upload_root.parent / "processed"))
    monkeypatch.setattr(settings, "chroma_persist_directory", str(upload_root.parent / "chroma"))
    chroma = ChromaService(
        persist_directory=upload_root.parent / "chroma",
        collection_name="knowledge_chunks_v1",
        embedding_model_name=settings.gemini_embedding_model,
        configured_dimensions=3,
    )
    embeddings = GeminiEmbeddingService(DeterministicEmbeddingModel())

    register_and_login(owner, "e2e-owner@example.com", "E2E Owner")
    workspace = make_workspace(owner, "E2E Policy Workspace")
    files = [
        ("policy.pdf", pdf_bytes()),
        ("faq.docx", docx_bytes()),
        ("notes.txt", b"Standard shipping takes five business days."),
    ]
    document_ids = []
    for filename, content in files:
        response = upload(owner, workspace["id"], filename, content)
        assert response.status_code == 201
        document_ids.append(response.json()["id"])

    for document_id in document_ids:
        processed = owner.post(
            f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/process",
            headers=csrf_headers(owner),
        )
        assert processed.status_code == 202

    for document_id in document_ids:
        with session_factory() as session:
            document = session.get(Document, document_id)
            job = queue_indexing(session, document=document, user_id=document.uploaded_by)
            process_indexing_job(
                job.id,
                session_factory,
                embedding_service=embeddings,
                chroma_service=chroma,
            )
    assert chroma.collection.count() == 3

    retrieval = SemanticRetrievalService(
        embedding_service=embeddings, chroma_service=chroma
    )
    with session_factory() as session:
        results = retrieval.search(
            session, workspace_id=workspace["id"], query="return policy", top_k=3
        )
    assert results and results[0].workspace_id == workspace["id"]

    from backend.app.api.routes import search as search_routes

    monkeypatch.setattr(search_routes, "SemanticRetrievalService", lambda: retrieval)
    searched = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/search",
        json={"query": "return policy"},
        headers=csrf_headers(owner),
    )
    assert searched.status_code == 200
    assert searched.json()["results"][0]["workspace_id"] == workspace["id"]

    class FakePipeline:
        async def answer(self, session, **kwargs):
            context = build_context(results[:1])
            return RAGAnswer(
                answer="Returns are accepted within thirty days [S1].",
                status="answered",
                sources=context.sources,
                total_retrieved=1,
            )

    monkeypatch.setattr(conversation_service, "RAGPipeline", FakePipeline)
    first_chat = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/chat",
        json={"query": "What is the return policy?"},
        headers=csrf_headers(owner),
    )
    assert first_chat.status_code == 200
    conversation_id = first_chat.json()["conversation_id"]
    second_chat = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/chat",
        json={
            "query": "How long is that period?",
            "conversation_id": conversation_id,
        },
        headers=csrf_headers(owner),
    )
    assert second_chat.status_code == 200
    history = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}"
    )
    assert history.status_code == 200
    assert len(history.json()["messages"]) == 4

    deleted_document = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_ids[0]}",
        headers=csrf_headers(owner),
    )
    assert deleted_document.status_code == 204
    assert chroma.collection.count() == 2

    deleted_workspace = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}", headers=csrf_headers(owner)
    )
    assert deleted_workspace.status_code == 204
    assert chroma.collection.count() == 0
    with session_factory() as session:
        assert session.query(Document).count() == 0
