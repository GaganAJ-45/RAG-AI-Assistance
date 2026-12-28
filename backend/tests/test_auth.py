"""Authentication API tests using an isolated in-memory test database."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.config import settings
from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.main import app


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Provide an isolated client and database for each test."""

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    previous_secret = settings.jwt_secret_key
    previous_environment = settings.environment
    settings.jwt_secret_key = "test-only-secret-that-is-long-enough"
    settings.environment = "test"

    with TestClient(app) as test_client:
        yield test_client

    settings.jwt_secret_key = previous_secret
    settings.environment = previous_environment
    app.dependency_overrides.clear()
    engine.dispose()


def registration_payload(email: str = "user@example.com") -> dict[str, str]:
    return {
        "full_name": "Example User",
        "email": email,
        "password": "StrongPassword123!",
    }


def test_registers_normalized_user_without_returning_hash(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={**registration_payload(), "email": " User@Example.COM "},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "user@example.com"
    assert body["role"] == "user"
    assert "hashed_password" not in body
    assert "password" not in body


def test_registration_cannot_escalate_role_and_duplicate_is_rejected(
    client: TestClient,
) -> None:
    first = client.post(
        "/api/v1/auth/register",
        json={**registration_payload(), "role": "admin"},
    )
    duplicate = client.post("/api/v1/auth/register", json=registration_payload())

    assert first.status_code == 201
    assert first.json()["role"] == "user"
    assert duplicate.status_code == 409


def test_weak_registration_password_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={**registration_payload(), "password": "weakpassword"},
    )

    assert response.status_code == 422
    assert "weakpassword" not in response.text


def test_password_whitespace_is_significant(client: TestClient) -> None:
    payload = registration_payload()
    payload["password"] = " " + payload["password"] + " "
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/login", json=payload).status_code == 200
    payload["password"] = payload["password"].strip()
    assert client.post("/api/v1/auth/login", json=payload).status_code == 401


def test_login_sets_cookie_and_current_user_is_protected(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=registration_payload())
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "USER@example.com", "password": "StrongPassword123!"},
    )

    assert response.status_code == 200
    assert "access_token" not in response.json()
    assert "password" not in response.json()
    cookie_header = response.headers["set-cookie"].lower()
    assert "knowledge_assistant_access=" in cookie_header
    assert "httponly" in cookie_header
    assert "samesite=lax" in cookie_header
    assert client.get("/api/v1/auth/me").json()["email"] == "user@example.com"


def test_invalid_credentials_are_generic(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "WrongPassword1"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_logout_requires_csrf_and_clears_session(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=registration_payload())
    client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "StrongPassword123!"},
    )

    csrf_token = client.cookies.get("knowledge_assistant_csrf")
    missing_csrf = client.post("/api/v1/auth/logout")
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert missing_csrf.status_code == 403
    assert logged_out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
