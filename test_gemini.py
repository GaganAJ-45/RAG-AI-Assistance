"""Manual embedding smoke test. Running this file uses Gemini quota."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


def main() -> int:
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        print("Set GOOGLE_API_KEY before running this check.")
        return 1
    try:
        dimensions = int(os.getenv("GEMINI_EMBEDDING_DIMENSIONS") or "3072")
        with genai.Client(api_key=key) as client:
            result = client.models.embed_content(
                model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                contents="A short sample for an embedding check.",
                config=types.EmbedContentConfig(output_dimensionality=dimensions),
            )
            actual = len(result.embeddings[0].values)
        print("Embedding dimensions:", actual)
        return int(actual != dimensions)
    except Exception as exc:  # noqa: BLE001 - CLI must never emit provider tracebacks
        print("Embedding check failed:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
