"""Managed persistent ChromaDB collection and idempotent vector operations."""

from functools import lru_cache
from pathlib import Path

import chromadb
from llama_index.core.schema import MetadataMode
from llama_index.vector_stores.chroma import ChromaVectorStore

from ...core.config import get_chroma_persist_directory, settings


class ChromaConfigurationError(Exception):
    """Raised when a collection cannot safely accept the configured vectors."""


class ChromaStorageError(Exception):
    """Raised when a vector-store cleanup operation cannot complete."""


class ChromaService:
    """Wrap one persistent collection and its LlamaIndex vector-store adapter."""

    def __init__(
        self,
        *,
        persist_directory: Path,
        collection_name: str,
        embedding_model_name: str,
        configured_dimensions: int | None,
        mode: str = "persistent",
        http_host: str = "localhost",
        http_port: int = 8000,
        http_ssl: bool = False,
        http_api_key: str | None = None,
    ) -> None:
        if mode.lower() in {"http", "server", "remote"}:
            headers = {"Authorization": f"Bearer {http_api_key}"} if http_api_key else None
            self.client = chromadb.HttpClient(
                host=http_host,
                port=http_port,
                ssl=http_ssl,
                headers=headers,
            )
            self.collection_was_existing = collection_name in {
                item.name if hasattr(item, "name") else item
                for item in self.client.list_collections()
            }
        else:
            persist_directory.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=str(persist_directory))
            existing_collections = self.client.list_collections()
            self.collection_was_existing = any(
                (item.name if hasattr(item, "name") else item) == collection_name
                for item in existing_collections
            )
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={
                "collection_schema_version": "1",
                "embedding_model_name": embedding_model_name,
                "embedding_dimensions": configured_dimensions or "unknown",
                "distance_metric": "cosine",
                "hnsw:space": "cosine",
            },
        )
        # LlamaIndex's adapter is retained as the canonical integration object.
        # Chroma upsert is used below because the adapter's add() is insert-only,
        # while deterministic IDs require safe reindexing.
        self.vector_store = ChromaVectorStore(chroma_collection=self.collection)
        self.embedding_model_name = embedding_model_name
        self.configured_dimensions = configured_dimensions

    def validate_compatibility(self) -> None:
        """Reject a collection that would mix incompatible vector schemas."""

        metadata = self.collection.metadata or {}
        existing_model = metadata.get("embedding_model_name")
        count = self.collection.count()
        if count and existing_model != self.embedding_model_name:
            raise ChromaConfigurationError(
                "The configured embedding model is incompatible with this collection."
            )
        existing_dimensions = metadata.get("embedding_dimensions")
        if count and existing_dimensions in {None, "unknown", ""}:
            raise ChromaConfigurationError(
                "The Chroma collection is missing embedding dimension metadata."
            )
        if existing_dimensions not in {None, "unknown", ""}:
            try:
                existing_dimensions = int(existing_dimensions)
            except (TypeError, ValueError) as exc:
                raise ChromaConfigurationError(
                    "The Chroma collection has invalid embedding metadata."
                ) from exc
            if (
                self.configured_dimensions is not None
                and existing_dimensions != self.configured_dimensions
            ):
                raise ChromaConfigurationError(
                    "The configured embedding dimensions are incompatible with this collection."
                )
        distance_metric = metadata.get("hnsw:space") or metadata.get("distance_metric")
        collection_configuration = getattr(self.collection, "configuration", None)
        if isinstance(collection_configuration, dict):
            hnsw_configuration = collection_configuration.get("hnsw")
            if isinstance(hnsw_configuration, dict):
                distance_metric = hnsw_configuration.get("space") or distance_metric
        if self.collection_was_existing and distance_metric != "cosine":
            raise ChromaConfigurationError(
                "The Chroma collection uses an incompatible distance metric."
            )

    def set_embedding_dimensions(self, dimensions: int) -> None:
        """Record and validate the actual dimension before vectors are stored."""

        self.validate_compatibility()
        metadata = dict(self.collection.metadata or {})
        metadata.pop("hnsw:space", None)
        existing = metadata.get("embedding_dimensions")
        if existing not in {None, "unknown", ""} and int(existing) != dimensions:
            raise ChromaConfigurationError(
                "The Chroma collection already contains a different embedding dimension."
            )
        metadata.update(
            {
                "embedding_model_name": self.embedding_model_name,
                "embedding_dimensions": dimensions,
                "collection_schema_version": "1",
                "distance_metric": "cosine",
            }
        )
        self.collection.modify(metadata=metadata)

    def upsert_nodes(self, nodes: list, *, embeddings: list[list[float]]) -> None:
        """Upsert deterministic node IDs with primitive source metadata."""

        if len(nodes) != len(embeddings):
            raise ValueError("Every vector must correspond to exactly one node.")
        if not nodes:
            return
        self.collection.upsert(
            ids=[node.node_id for node in nodes],
            embeddings=embeddings,
            documents=[
                node.get_content(metadata_mode=MetadataMode.NONE) for node in nodes
            ],
            metadatas=[self._metadata(node.metadata) for node in nodes],
        )

    def document_vector_ids(self, *, workspace_id: int, document_id: int) -> list[str]:
        result = self.collection.get(
            where={
                "$and": [
                    {"workspace_id": workspace_id},
                    {"document_id": document_id},
                ]
            },
            include=[],
        )
        return list(result.get("ids", []))

    def delete_document_vectors(self, *, workspace_id: int, document_id: int) -> None:
        """Delete only vectors matching both workspace and document IDs."""

        self.collection.delete(
            where={
                "$and": [
                    {"workspace_id": workspace_id},
                    {"document_id": document_id},
                ]
            }
        )

    @staticmethod
    def _metadata(metadata: dict) -> dict:
        sanitized: dict[str, str | int | float | bool] = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, (str, int, float, bool)):
                sanitized[key] = value
            else:
                sanitized[key] = str(value)
        return sanitized


@lru_cache(maxsize=8)
def get_chroma_service(
    persist_directory: str,
    collection_name: str,
    embedding_model_name: str,
    configured_dimensions: int | None,
    mode: str = "persistent",
    http_host: str = "localhost",
    http_port: int = 8000,
    http_ssl: bool = False,
    http_api_key: str | None = None,
) -> ChromaService:
    """Reuse one persistent client per configured collection in this process."""

    return ChromaService(
        persist_directory=Path(persist_directory),
        collection_name=collection_name,
        embedding_model_name=embedding_model_name,
        configured_dimensions=configured_dimensions,
        mode=mode,
        http_host=http_host,
        http_port=http_port,
        http_ssl=http_ssl,
        http_api_key=http_api_key,
    )


def configured_chroma_service() -> ChromaService:
    """Return the application-configured persistent collection."""

    return get_chroma_service(
        str(get_chroma_persist_directory()),
        settings.chroma_collection_name,
        settings.gemini_embedding_model,
        settings.gemini_embedding_dimensions,
        settings.chroma_mode,
        settings.chroma_http_host,
        settings.chroma_http_port,
        settings.chroma_http_ssl,
        settings.chroma_http_api_key,
    )


def delete_document_vectors(*, workspace_id: int, document_id: int) -> None:
    """Delete only one authorized document's vectors from the shared collection."""

    try:
        configured_chroma_service().delete_document_vectors(
            workspace_id=workspace_id, document_id=document_id
        )
    except Exception as exc:  # Chroma exposes provider-specific exception classes
        raise ChromaStorageError(
            "The document vectors could not be removed safely."
        ) from exc
