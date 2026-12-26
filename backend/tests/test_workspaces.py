"""Workspace CRUD, membership, authorization and isolation tests."""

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
def clients() -> Generator[tuple[TestClient, TestClient, sessionmaker[Session]], None, None]:
    """Provide two isolated browser sessions over one isolated database."""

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
    old_secret = settings.jwt_secret_key
    old_environment = settings.environment
    settings.jwt_secret_key = "workspace-test-secret-that-is-long-enough"
    settings.environment = "test"

    with TestClient(app) as first, TestClient(app) as second:
        yield first, second, session_factory

    settings.jwt_secret_key = old_secret
    settings.environment = old_environment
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


def create_workspace(client: TestClient, name: str = "Python Learning") -> dict:
    response = client.post(
        "/api/v1/workspaces",
        json={"name": name, "description": "A focused knowledge base."},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201
    return response.json()


def test_workspace_crud_and_pagination(clients) -> None:
    owner, _, _ = clients
    register_and_login(owner, "owner@example.com", "Workspace Owner")
    first = create_workspace(owner)
    second = create_workspace(owner, "Database Management")

    listing = owner.get("/api/v1/workspaces?limit=1&offset=0")
    details = owner.get(f"/api/v1/workspaces/{first['id']}")
    update = owner.patch(
        f"/api/v1/workspaces/{first['id']}",
        json={"name": "Python Notes", "description": "Updated description"},
        headers=csrf_headers(owner),
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 2
    assert len(listing.json()["items"]) == 1
    assert details.json()["current_user_role"] == "owner"
    assert details.json()["member_count"] == 1
    assert details.json()["members"][0]["role"] == "owner"
    assert update.status_code == 200
    assert update.json()["name"] == "Python Notes"
    assert second["id"] != first["id"]

    deleted = owner.delete(
        f"/api/v1/workspaces/{second['id']}", headers=csrf_headers(owner)
    )
    assert deleted.status_code == 204
    assert owner.get(f"/api/v1/workspaces/{second['id']}").status_code == 404


def test_workspace_name_validation_and_authentication(clients) -> None:
    owner, _, _ = clients
    register_and_login(owner, "validation@example.com", "Validation User")
    whitespace = owner.post(
        "/api/v1/workspaces",
        json={"name": "   ", "description": ""},
        headers=csrf_headers(owner),
    )
    too_long = owner.post(
        "/api/v1/workspaces",
        json={"name": "x" * 101, "description": ""},
        headers=csrf_headers(owner),
    )
    unauthenticated = TestClient(app).post(
        "/api/v1/workspaces", json={"name": "Private", "description": ""}
    )

    assert whitespace.status_code == 422
    assert too_long.status_code == 422
    assert unauthenticated.status_code == 401


def test_membership_permissions_and_private_workspace_isolation(clients) -> None:
    owner, member, _ = clients
    register_and_login(owner, "owner2@example.com", "Owner Two")
    workspace = create_workspace(owner, "Shared Research")
    register_and_login(member, "member@example.com", "Member User")

    add = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "member@example.com", "role": "editor"},
        headers=csrf_headers(owner),
    )
    duplicate = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "member@example.com", "role": "viewer"},
        headers=csrf_headers(owner),
    )
    member_details = member.get(f"/api/v1/workspaces/{workspace['id']}")
    forbidden_update = member.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Attempted Rename"},
        headers=csrf_headers(member),
    )
    forbidden_delete = member.delete(
        f"/api/v1/workspaces/{workspace['id']}", headers=csrf_headers(member)
    )

    assert add.status_code == 201
    assert duplicate.status_code == 409
    assert member_details.status_code == 200
    assert member_details.json()["current_user_role"] == "editor"
    assert member_details.json()["member_count"] == 2
    assert forbidden_update.status_code == 403
    assert forbidden_delete.status_code == 403

    unrelated = TestClient(app)
    register_and_login(unrelated, "unrelated@example.com", "Unrelated User")
    assert unrelated.get(f"/api/v1/workspaces/{workspace['id']}").status_code == 404
    assert unrelated.get("/api/v1/workspaces").json()["total"] == 0


def test_owner_can_manage_roles_and_delete_membership_rows(clients) -> None:
    owner, member, session_factory = clients
    register_and_login(owner, "owner3@example.com", "Owner Three")
    workspace = create_workspace(owner, "Team Notes")
    register_and_login(member, "viewer@example.com", "Viewer User")

    added = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers=csrf_headers(owner),
    )
    member_id = added.json()["user_id"]
    changed = owner.patch(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_id}",
        json={"role": "editor"},
        headers=csrf_headers(owner),
    )
    removed = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/{member_id}",
        headers=csrf_headers(owner),
    )
    owner_self_remove = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/members/1",
        headers=csrf_headers(owner),
    )

    assert added.status_code == 201
    assert changed.status_code == 200
    assert changed.json()["role"] == "editor"
    assert removed.status_code == 204
    assert owner_self_remove.status_code in {404, 409}

    deleted_workspace = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}", headers=csrf_headers(owner)
    )
    assert deleted_workspace.status_code == 204
    with session_factory() as session:
        assert session.query(
            __import__(
                "backend.app.models.workspace_member",
                fromlist=["WorkspaceMember"],
            ).WorkspaceMember
        ).count() == 0


def test_dashboard_activity_is_user_scoped_and_paginated(clients) -> None:
    owner, member, _ = clients
    register_and_login(owner, "activity-owner@example.com", "Activity Owner")
    workspace = create_workspace(owner, "Activity Workspace")
    updated = owner.patch(
        f"/api/v1/workspaces/{workspace['id']}",
        json={"name": "Updated Activity Workspace"},
        headers=csrf_headers(owner),
    )
    register_and_login(member, "activity-member@example.com", "Activity Member")

    assert updated.status_code == 200
    owner_page = owner.get("/api/v1/activity?limit=1&offset=0")
    member_page = member.get("/api/v1/activity?limit=10&offset=0")

    assert owner_page.status_code == 200
    assert owner_page.json()["total"] >= 2
    assert len(owner_page.json()["items"]) == 1
    assert owner_page.json()["items"][0]["event_type"] == "workspace_updated"
    assert member_page.status_code == 200
    assert member_page.json()["total"] == 0
