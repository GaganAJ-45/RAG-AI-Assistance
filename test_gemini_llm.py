import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


# Load environment variables from project root
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Read configuration
API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("GEMINI_LLM_MODEL", "gemini-3.8-flash")

# Validate configuration
if not API_KEY:
    print("ERROR: GOOGLE_API_KEY not found in .env")
    sys.exit(1)


client = None

try:
    # Initialize Gemini client
    client = genai.Client(api_key=API_KEY)

    print(f"Connecting to Gemini model: {MODEL}")

    # Send a text-generation request
    response = client.models.generate_content(
        model=MODEL,
        contents="Explain what Python is in exactly three sentences.",
        config=types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=256
        )
    )

    # Extract generated response
    answer = response.text

    if not answer or not answer.strip():
        raise RuntimeError("Gemini returned an empty response.")

    print("\nSUCCESS: Gemini LLM is working!")
    print("Model:", MODEL)

    print("\nGenerated Response:")
    print("-" * 50)
    print(answer)
    print("-" * 50)

    # Display token usage when available
    usage = response.usage_metadata

    if usage:
        print("\nToken Usage:")
        print("Prompt tokens:", usage.prompt_token_count)
        print("Response tokens:", usage.candidates_token_count)
        print("Total tokens:", usage.total_token_count)

except Exception as error:
    print("\nFAILED: Gemini LLM request unsuccessful.")
    print("Error type:", type(error).__name__)
    print("Error details:", error)
    sys.exit(1)

finally:
    if client is not None:
        client.close()