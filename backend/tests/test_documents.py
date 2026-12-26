"""Document upload, storage, retrieval and workspace-isolation tests."""

import zipfile
from collections.abc import Generator
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.config import settings
from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.main import app
from backend.app.models.document import Document


@pytest.fixture()
def document_context(
    tmp_path: Path,
) -> Generator[tuple[TestClient, TestClient, sessionmaker[Session], Path], None, None]:
    """Provide two browser sessions and isolated relational/file storage."""

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    upload_root = tmp_path / "uploads"

    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    old_secret = settings.jwt_secret_key
    old_environment = settings.environment
    old_upload_root = settings.upload_storage_root
    settings.jwt_secret_key = "document-test-secret-that-is-long-enough"
    settings.environment = "test"
    settings.upload_storage_root = str(upload_root)

    with TestClient(app) as owner, TestClient(app) as member:
        yield owner, member, session_factory, upload_root

    settings.jwt_secret_key = old_secret
    settings.environment = old_environment
    settings.upload_storage_root = old_upload_root
    app.dependency_overrides.clear()
    engine.dispose()


def register_and_login(client: TestClient, email: str, name: str) -> None:
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert registered.status_code == 201
    logged_in = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert logged_in.status_code == 200


def csrf_headers(client: TestClient) -> dict[str, str]:
    return {"X-CSRF-Token": str(client.cookies.get("knowledge_assistant_csrf"))}


def make_workspace(client: TestClient, name: str = "Document Workspace") -> dict:
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name, "description": "Workspace for uploads."},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201
    return response.json()


def upload(
    client: TestClient,
    workspace_id: int,
    filename: str,
    content: bytes,
    mime_type: str = "application/octet-stream",
):
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/documents",
        files={"file": (filename, content, mime_type)},
        headers=csrf_headers(client),
    )


def valid_docx() -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types></Types>")
        archive.writestr("word/document.xml", "<document></document>")
    return buffer.getvalue()


def test_uploads_supported_formats_and_stores_safe_metadata(document_context) -> None:
    owner, _, session_factory, upload_root = document_context
    register_and_login(owner, "docs-owner@example.com", "Document Owner")
    workspace = make_workspace(owner)

    pdf = upload(owner, workspace["id"], "guide.pdf", b"%PDF-1.7\nbody")
    docx = upload(owner, workspace["id"], "notes.docx", valid_docx())
    text = upload(owner, workspace["id"], "readme.txt", b"UTF-8 notes\n")

    assert pdf.status_code == 201
    assert docx.status_code == 201
    assert text.status_code == 201
    assert pdf.json()["status"] == "uploaded"
    assert pdf.json()["file_type"] == "PDF"
    assert "storage_path" not in pdf.json()
    assert "checksum" not in pdf.json()
    assert (upload_root / "workspaces" / str(workspace["id"])).is_dir()
    with session_factory() as session:
        stored = session.scalars(select(Document)).all()
        assert len(stored) == 3
        assert all(document.storage_path.startswith("workspaces/") for document in stored)
        assert all(Path(document.storage_path).name != document.original_filename for document in stored)


def test_upload_validation_and_duplicate_detection(document_context) -> None:
    owner, _, _, _ = document_context
    register_and_login(owner, "validation-docs@example.com", "Validation Owner")
    workspace = make_workspace(owner)
    content = b"plain text"

    first = upload(owner, workspace["id"], "notes.txt", content)
    duplicate = upload(owner, workspace["id"], "renamed.txt", content)
    bad_pdf = upload(owner, workspace["id"], "bad.pdf", b"not a pdf")
    bad_docx = upload(owner, workspace["id"], "bad.docx", b"not a zip")
    bad_txt = upload(owner, workspace["id"], "bad.txt", b"\x00\x01\x02")
    unsupported = upload(owner, workspace["id"], "image.png", b"not supported")
    empty = upload(owner, workspace["id"], "empty.txt", b"")

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert bad_pdf.status_code == 415
    assert bad_docx.status_code == 415
    assert bad_txt.status_code in {415, 422}
    assert unsupported.status_code == 415
    assert empty.status_code in {415, 422}


def test_document_listing_search_filter_details_and_download(document_context) -> None:
    owner, _, _, _ = document_context
    register_and_login(owner, "listing@example.com", "Listing Owner")
    workspace = make_workspace(owner)
    uploaded = upload(owner, workspace["id"], "Python Guide.TXT", b"Python content")
    upload(owner, workspace["id"], "database.pdf", b"%PDF-1.7\ncontent")
    document_id = uploaded.json()["id"]

    listing = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents?search=python&file_type=TXT&status=uploaded"
    )
    details = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}"
    )
    download_response = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}/download"
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["original_filename"] == "Python Guide.TXT"
    assert details.status_code == 200
    assert details.json()["id"] == document_id
    assert download_response.status_code == 200
    assert download_response.content == b"Python content"
    assert "Python Guide.TXT" in unquote(
        download_response.headers["content-disposition"]
    )


def test_workspace_roles_control_upload_and_delete(document_context) -> None:
    owner, member, _, _ = document_context
    register_and_login(owner, "permission-owner@example.com", "Permission Owner")
    workspace = make_workspace(owner)
    register_and_login(member, "permission-member@example.com", "Permission Member")
    add_member = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "permission-member@example.com", "role": "editor"},
        headers=csrf_headers(owner),
    )
    assert add_member.status_code == 201
    editor_upload = upload(member, workspace["id"], "editor.txt", b"editor content")
    assert editor_upload.status_code == 201
    editor_delete = member.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{editor_upload.json()['id']}",
        headers=csrf_headers(member),
    )
    assert editor_delete.status_code == 204

    owner.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{add_member.json()['user_id']}",
        json={"role": "viewer"},
        headers=csrf_headers(owner),
    )
    viewer_upload = upload(member, workspace["id"], "viewer.txt", b"viewer content")
    assert viewer_upload.status_code == 403
    owner_upload = upload(owner, workspace["id"], "owner.txt", b"owner content")
    viewer_delete = member.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{owner_upload.json()['id']}",
        headers=csrf_headers(member),
    )
    assert viewer_delete.status_code == 403


def test_unrelated_user_cannot_list_download_or_delete_documents(document_context) -> None:
    owner, member, _, _ = document_context
    register_and_login(owner, "private-owner@example.com", "Private Owner")
    workspace = make_workspace(owner)
    document = upload(owner, workspace["id"], "private.txt", b"private content")
    register_and_login(member, "private-unrelated@example.com", "Unrelated User")

    listing = member.get(f"/api/v1/workspaces/{workspace['id']}/documents")
    details = member.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document.json()['id']}"
    )
    download_response = member.get(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document.json()['id']}/download"
    )
    delete_response = member.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document.json()['id']}",
        headers=csrf_headers(member),
    )

    assert listing.status_code == 404
    assert details.status_code == 404
    assert download_response.status_code == 404
    assert delete_response.status_code == 404


def test_delete_removes_metadata_and_file(document_context) -> None:
    owner, _, session_factory, upload_root = document_context
    register_and_login(owner, "delete@example.com", "Delete Owner")
    workspace = make_workspace(owner)
    created = upload(owner, workspace["id"], "remove.txt", b"remove me")
    document_id = created.json()["id"]
    with session_factory() as session:
        stored_path = session.get(Document, document_id).storage_path
    physical_path = upload_root / stored_path
    assert physical_path.is_file()

    response = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/documents/{document_id}",
        headers=csrf_headers(owner),
    )

    assert response.status_code == 204
    assert not physical_path.exists()
    with session_factory() as session:
        assert session.get(Document, document_id) is None
