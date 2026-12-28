"""Local operator diagnostic. Never print private vectors, metadata or text."""

import chromadb

from backend.app.core.config import get_chroma_persist_directory, settings


def main() -> int:
    directory = get_chroma_persist_directory()
    if settings.chroma_mode != "persistent" or not (directory / "chroma.sqlite3").is_file():
        print("No local persistent Chroma database configured.")
        return 1
    try:
        client = chromadb.PersistentClient(path=str(directory))
        collection = client.get_collection(name=settings.chroma_collection_name)
        print("Total indexed chunks:", collection.count())
        return 0
    except Exception as exc:  # noqa: BLE001 - omit private store details from CLI output
        print("Collection check failed:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
