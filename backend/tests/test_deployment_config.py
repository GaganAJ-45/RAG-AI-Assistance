"""Deployment configuration and local storage compatibility tests."""

from pathlib import Path

import pytest

from backend.app.core.config import (
    ConfigurationError,
    Settings,
    settings,
    validate_production_settings,
)
from backend.app.services.blob_storage import get_blob_storage
from backend.app.services.document_processing import storage


@pytest.mark.parametrize("contents", [b"{}", b"\xff"])
def test_temporary_remote_chunks_are_removed(tmp_path, monkeypatch, contents) -> None:
    downloaded = tmp_path / "temporary-copy"
    downloaded.write_bytes(contents)

    class Remote:
        remote = True

        def materialize(self, key, directory):
            return downloaded

    monkeypatch.setattr(storage, "get_blob_storage", lambda kind: Remote())
    if contents == b"{}":
        assert storage.read_chunks_artifact("chunks.json") == "{}"
    else:
        with pytest.raises(UnicodeDecodeError):
            storage.read_chunks_artifact("chunks.json")
    assert not downloaded.exists()


def test_local_blob_storage_round_trip(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "source.txt"
    source.write_text("private test content", encoding="utf-8")
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "upload_storage_root", str(tmp_path / "uploads"))
    storage = get_blob_storage("uploads")
    storage.put_file(source, "workspaces/1/document.txt")
    materialized = storage.materialize("workspaces/1/document.txt", tmp_path)
    assert materialized.read_text(encoding="utf-8") == "private test content"
    storage.delete("workspaces/1/document.txt")
    assert not materialized.exists()


def test_production_configuration_requires_provider_and_database(monkeypatch) -> None:
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "jwt_secret_key", None)
    monkeypatch.setattr(settings, "google_api_key", None)
    monkeypatch.setattr(settings, "storage_backend", "local")
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        validate_production_settings()


def test_empty_embedding_dimension_is_accepted_as_unset() -> None:
    configured = Settings(gemini_embedding_dimensions="")
    assert configured.gemini_embedding_dimensions is None
