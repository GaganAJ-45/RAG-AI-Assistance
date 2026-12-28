"""Shared test isolation hooks."""

import pytest

from backend.app.core.config import settings
from backend.app.core.rate_limit import reset_rate_limits


@pytest.fixture(autouse=True)
def isolate_external_resources(monkeypatch, tmp_path) -> None:
    """Keep cleanup paths and provider defaults away from developer data."""

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "chroma_mode", "persistent")
    monkeypatch.setattr(settings, "chroma_persist_directory", str(tmp_path / "vectors"))
    monkeypatch.setattr(settings, "upload_storage_root", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "processed_storage_root", str(tmp_path / "processed"))


@pytest.fixture(autouse=True)
def clear_process_local_rate_limits() -> None:
    """Prevent one isolated test's synthetic client from affecting another."""

    reset_rate_limits()
    yield
    reset_rate_limits()
