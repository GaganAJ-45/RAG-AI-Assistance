"""End-to-end tests for extraction, chunking and processing authorization."""

import json
from io import BytesIO

import pymupdf
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.models.document import Document
from backend.tests.test_documents import (
    csrf_headers,
    make_workspace,
    register_and_login,
    upload,
)

pytest_plugins = ("backend.tests.test_documents",)


def make_pdf() -> bytes:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "The incident response policy requires notification within one hour.")
    result = pdf.tobytes()
    pdf.close()
    return result


def make_docx() -> bytes:
    document = DocxDocument()
    document.add_heading("Operations handbook", level=1)
    document.add_paragraph("Keep customer data private and report incidents promptly.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Owner"
    table.cell(0, 1).text = "Security"
    table.cell(1, 0).text = "Review"
    table.cell(1, 1).text = "Quarterly"
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def process(client: TestClient, workspace_id: int, document_id: int):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/documents/{document_id}/process",
        headers=csrf_headers(client),
    )


def test_supported_documents_are_extracted_chunked_and_stored(document_context) -> None:
    owner, _, session_factory, upload_root = document_context
    processed_root = upload_root.parent / "processed"
    old_processed_root = settings.processed_storage_root
    settings.processed_storage_root = str(processed_root)
    try:
        register_and_login(owner, "processing-owner@example.com", "Processing Owner")
        workspace = make_workspace(owner)
        sources = [
            ("policy.pdf", make_pdf(), "PDF"),
            ("handbook.docx", make_docx(), "DOCX"),
            ("notes.txt", b"Line one.\r\n\r\nLine two with\x0b control cleanup.", "TXT"),
        ]

        for filename, content, file_type in sources:
            created = upload(owner, workspace["id"], filename, content)
            assert created.status_code == 201
            document_id = created.json()["id"]
            started = process(owner, workspace["id"], document_id)
            assert started.status_code == 202
            status = owner.get(
                f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/processing"
            )
            assert status.status_code == 200
            payload = status.json()
            assert payload["document_status"] == "chunked"
            assert payload["total_chunks"] >= 1
            assert payload["latest_job"]["status"] == "chunked"
            assert owner.get(
                f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/processing/history"
            ).json()[0]["attempt_number"] == 1

            with session_factory() as session:
                stored = session.get(Document, document_id)
                assert stored is not None
                artifact_path = processed_root / stored.processed_storage_path
                assert stored.status == "chunked"
                assert stored.processed_storage_path.startswith("workspaces/")
            artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
            assert artifact["file_type"] == file_type
            assert artifact["chunk_count"] >= 1
            assert all(chunk["text"] for chunk in artifact["chunks"])
            assert all(chunk["metadata"]["document_id"] == document_id for chunk in artifact["chunks"])
            if file_type == "PDF":
                assert artifact["chunks"][0]["metadata"]["page_number"] == 1
        listing = owner.get(f"/api/v1/workspaces/{workspace['id']}/documents?status=chunked")
        assert listing.status_code == 200
        assert listing.json()["total"] == len(sources)
    finally:
        settings.processed_storage_root = old_processed_root


def test_processing_requires_editor_or_owner_and_is_workspace_scoped(document_context) -> None:
    owner, member, _, _ = document_context
    register_and_login(owner, "processing-access-owner@example.com", "Access Owner")
    workspace = make_workspace(owner)
    created = upload(owner, workspace["id"], "private.txt", b"private processing content")
    register_and_login(member, "processing-access-member@example.com", "Access Member")
    add_member = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "processing-access-member@example.com", "role": "viewer"},
        headers=csrf_headers(owner),
    )
    assert add_member.status_code == 201
    document_id = created.json()["id"]

    denied = process(member, workspace["id"], document_id)
    assert denied.status_code == 403
    status = member.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/processing"
    )
    assert status.status_code == 200
    unrelated = member.get("/api/v1/workspaces/999999/documents/1/processing")
    assert unrelated.status_code == 404


def test_processing_failure_is_safe_and_retryable(document_context) -> None:
    owner, _, _, _ = document_context
    register_and_login(owner, "processing-failure@example.com", "Failure Owner")
    workspace = make_workspace(owner)
    empty_pdf = pymupdf.open()
    empty_pdf.new_page()
    empty_pdf_bytes = empty_pdf.tobytes()
    empty_pdf.close()
    created = upload(owner, workspace["id"], "scanned.pdf", empty_pdf_bytes)
    assert created.status_code == 201
    document_id = created.json()["id"]

    started = process(owner, workspace["id"], document_id)
    assert started.status_code == 202
    status = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/processing"
    ).json()
    assert status["document_status"] == "failed"
    assert status["latest_job"]["status"] == "failed"
    assert "Traceback" not in (status["latest_job"]["error_message"] or "")

    retry = process(owner, workspace["id"], document_id)
    assert retry.status_code == 202
    history = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/processing/history"
    ).json()
    assert len(history) == 2
    assert history[0]["attempt_number"] == 2
