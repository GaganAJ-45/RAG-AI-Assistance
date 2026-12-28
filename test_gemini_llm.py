"""Manual generation smoke test. Running this file uses Gemini quota."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


def main() -> int:
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GOOGLE_API_KEY")
    model = os.getenv("GEMINI_LLM_MODEL")
    if not key or not model:
        print("Set GOOGLE_API_KEY and GEMINI_LLM_MODEL before running this check.")
        return 1
    try:
        with genai.Client(api_key=key) as client:
            response = client.models.generate_content(
                model=model,
                contents="Explain Python in one sentence.",
                config=types.GenerateContentConfig(temperature=0.2, max_output_tokens=256),
            )
            if not (response.text or "").strip():
                print("Generation returned no text.")
                return 1
        print("Generation check passed.")
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI must never emit provider tracebacks
        print("Generation check failed:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
