"""Tests for the initial API foundation."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_endpoint_returns_expected_payload() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "Knowledge Assistant",
    }


def test_frontend_is_served_from_root() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Knowledge Assistant" in response.text


def test_frontend_assets_are_served() -> None:
    css_response = client.get("/assets/css/style.css")
    js_response = client.get("/assets/js/app.js")

    assert css_response.status_code == 200
    assert "--color-primary" in css_response.text
    assert js_response.status_code == 200
    assert "setSidebarState" in js_response.text
