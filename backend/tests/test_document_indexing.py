"""Embedding, Chroma persistence, idempotency and indexing authorization tests."""

import json

import pytest
from fastapi.testclient import TestClient

from backend.app.api.routes import document_indexing as indexing_routes
from backend.app.core.config import settings
from backend.app.models.document import Document
from backend.app.rag.embeddings.embedding_service import (
    EmbeddingResponseError,
    GeminiEmbeddingService,
)
from backend.app.rag.indexing.indexing_service import (
    process_indexing_job,
    queue_indexing,
)
from backend.app.rag.vector_store.chroma_client import ChromaService
from backend.tests.test_documents import (
    csrf_headers,
    make_workspace,
    register_and_login,
    upload,
)

pytest_plugins = ("backend.tests.test_documents",)


class FakeEmbeddingModel:
    """Deterministic local substitute for the Gemini API in automated tests."""

    def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False):
        return [[float(len(text)), 1.0, 0.5] for text in texts]


def process_text(client: TestClient, workspace_id: int, document_id: int):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/process",
        headers=csrf_headers(client),
    )


def test_embedding_service_batches_and_validates_dimensions(monkeypatch) -> None:
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    monkeypatch.setattr(settings, "gemini_embedding_dimensions", None)
    service = GeminiEmbeddingService(FakeEmbeddingModel())
    result = service.embed_texts(["one", "two", "three"])
    assert len(result.embeddings) == 3
    assert result.dimensions == 3

    class InvalidEmbeddingModel:
        def get_text_embedding_batch(self, texts: list[str], show_progress: bool = False):
            return [[1.0], [1.0, 2.0]][: len(texts)]

    with pytest.raises(EmbeddingResponseError):
        GeminiEmbeddingService(InvalidEmbeddingModel()).embed_texts(["one", "two"])


def test_indexing_is_idempotent_and_removes_stale_vectors(document_context, monkeypatch) -> None:
    owner, _, session_factory, upload_root = document_context
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "gemini_embedding_dimensions", 3)
    monkeypatch.setattr(settings, "embedding_batch_size", 2)
    chroma_path = upload_root.parent / "chroma"
    monkeypatch.setattr(settings, "chroma_persist_directory", str(chroma_path))
    monkeypatch.setattr(settings, "processed_storage_root", str(upload_root.parent / "processed"))
    register_and_login(owner, "indexing-owner@example.com", "Indexing Owner")
    workspace = make_workspace(owner)
    created = upload(owner, workspace["id"], "index.txt", b"Index this document for vectors.")
    assert created.status_code == 201
    document_id = created.json()["id"]
    assert process_text(owner, workspace["id"], document_id).status_code == 202

    chroma = ChromaService(
        persist_directory=chroma_path,
        collection_name="knowledge_chunks_v1",
        embedding_model_name=settings.gemini_embedding_model,
        configured_dimensions=3,
    )
    embedding_service = GeminiEmbeddingService(FakeEmbeddingModel())

    def run_index() -> None:
        with session_factory() as session:
            document = session.get(Document, document_id)
            job = queue_indexing(session, document=document, user_id=document.uploaded_by)
            process_indexing_job(
                job.id,
                session_factory,
                embedding_service=embedding_service,
                chroma_service=chroma,
            )

    run_index()
    assert chroma.collection.count() == 1
    indexed_status = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/indexing"
    )
    assert indexed_status.status_code == 200
    assert indexed_status.json()["indexing_status"] == "indexed"
    assert indexed_status.json()["indexed_chunks"] == 1
    assert owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/indexing-jobs"
    ).json()[0]["status"] == "indexed"
    run_index()
    assert chroma.collection.count() == 1

    with session_factory() as session:
        document = session.get(Document, document_id)
        artifact_path = upload_root.parent / "processed" / document.processed_storage_path
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    artifact["chunks"].append(
        {
            "chunk_id": f"doc_{document_id}_chunk_000001",
            "chunk_index": 1,
            "text": "A second chunk for replacement testing.",
            "metadata": {"document_id": document_id, "workspace_id": workspace["id"]},
        }
    )
    artifact["chunk_count"] = 2
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
    run_index()
    assert chroma.collection.count() == 2

    artifact["chunks"] = artifact["chunks"][:1]
    artifact["chunk_count"] = 1
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
    run_index()
    assert chroma.collection.count() == 1
    records = chroma.collection.get(include=["metadatas", "documents"])
    metadata = records["metadatas"][0]
    assert metadata["workspace_id"] == workspace["id"]
    assert metadata["document_id"] == document_id
    assert metadata["filename"] == "index.txt"
    assert metadata["owner_user_id"] == 1
    restarted = ChromaService(
        persist_directory=chroma_path,
        collection_name="knowledge_chunks_v1",
        embedding_model_name=settings.gemini_embedding_model,
        configured_dimensions=3,
    )
    assert restarted.collection.count() == 1

    deleted = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}",
        headers=csrf_headers(owner),
    )
    assert deleted.status_code == 204
    assert chroma.collection.count() == 0


def test_indexing_api_checks_role_and_missing_gemini_configuration(document_context, monkeypatch) -> None:
    owner, member, _, upload_root = document_context
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "chroma_persist_directory", str(upload_root.parent / "chroma"))
    monkeypatch.setattr(settings, "processed_storage_root", str(upload_root.parent / "processed"))
    register_and_login(owner, "indexing-access-owner@example.com", "Access Owner")
    workspace = make_workspace(owner)
    created = upload(owner, workspace["id"], "private.txt", b"private indexing text")
    document_id = created.json()["id"]
    assert process_text(owner, workspace["id"], document_id).status_code == 202
    register_and_login(member, "indexing-access-member@example.com", "Access Member")
    added = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "indexing-access-member@example.com", "role": "viewer"},
        headers=csrf_headers(owner),
    )
    assert added.status_code == 201

    viewer_response = member.post(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/index",
        headers=csrf_headers(member),
    )
    assert viewer_response.status_code == 403
    owner_response = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/index",
        headers=csrf_headers(owner),
    )
    assert owner_response.status_code == 503

    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(
        indexing_routes,
        "process_indexing_job",
        lambda job_id, session_factory: None,
    )
    queued = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/index",
        headers=csrf_headers(owner),
    )
    assert queued.status_code == 202
    assert queued.json()["indexing_status"] == "indexing"
    history = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/indexing-jobs"
    )
    assert history.status_code == 200
    assert history.json()[0]["status"] == "indexing"
