"""Regression tests for authentication, abuse controls and safe responses."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.routes import auth
from backend.app.core.config import settings
from backend.app.core.security import AUTH_COOKIE_NAME
from backend.tests.test_auth import registration_payload
from backend.tests.test_documents import (
    make_workspace,
    register_and_login,
    upload,
)

pytest_plugins = ("backend.tests.test_auth", "backend.tests.test_documents")


@pytest.mark.parametrize("error, status", [(SQLAlchemyError, 503), (RuntimeError, 500)])
def test_request_failures_keep_sensitive_values_out_of_logs(
    client, monkeypatch, caplog, error, status
) -> None:
    def fail(*args, **kwargs):
        raise error("private-query-marker")

    monkeypatch.setattr(auth, "authenticate_user", fail)
    response = client.post(
        "/api/v1/auth/login",
        json=registration_payload(),
        headers={"X-Request-ID": "untrusted-request-marker"},
    )
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"] != "untrusted-request-marker"
    assert "private-query-marker" not in response.text + caplog.text
    assert "untrusted-request-marker" not in caplog.text


def test_invalid_expired_and_missing_tokens_are_rejected(client, monkeypatch) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.set(AUTH_COOKIE_NAME, "not-a-jwt")
    assert client.get("/api/v1/auth/me").status_code == 401
    registered = client.post("/api/v1/auth/register", json=registration_payload())
    assert registered.status_code == 201
    expired = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
            "type": "access",
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    client.cookies.set(AUTH_COOKIE_NAME, expired)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_csrf_mismatch_and_security_headers_are_rejected_or_present(client) -> None:
    client.post("/api/v1/auth/register", json=registration_payload())
    client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "StrongPassword123!"},
    )
    response = client.post(
        "/api/v1/auth/logout", headers={"X-CSRF-Token": "wrong-token"}
    )
    assert response.status_code == 403
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-request-id"]


def test_auth_rate_limit_returns_retry_after(client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "auth_rate_limit_per_window", 2)
    for _ in range(2):
        assert client.post(
            "/api/v1/auth/login",
            json={"email": "missing@example.com", "password": "WrongPassword1"},
        ).status_code == 401
    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "WrongPassword1"},
    )
    assert limited.status_code == 429
    assert limited.headers["retry-after"]


def test_non_generic_mime_mismatch_is_rejected(document_context) -> None:
    owner, _, _, _ = document_context
    register_and_login(owner, "mime@example.com", "MIME Owner")
    workspace = make_workspace(owner)
    response = upload(
        owner, workspace["id"], "notes.txt", b"plain text", "application/pdf"
    )
    assert response.status_code == 415
