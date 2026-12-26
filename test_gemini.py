import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai


# Load environment variables from project root
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

# Get API key
api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    print("ERROR: GOOGLE_API_KEY not found in .env")
    sys.exit(1)


try:
    # Initialize Gemini client
    client = genai.Client(api_key=api_key)

    print("Connecting to Gemini Embedding API...")

    # Generate embedding
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents="Python is a programming language used for AI and software development."
    )

    # Extract embedding
    embedding = response.embeddings[0].values

    if not embedding:
        raise ValueError("Empty embedding received.")

    print("\nSUCCESS: Gemini API is working!")
    print("Model: gemini-embedding-001")
    print("Embedding dimensions:", len(embedding))
    print("First 5 values:", embedding[:5])

except Exception as error:
    print("\nFAILED: Gemini API request unsuccessful.")
    print("Error type:", type(error).__name__)
    print("Error details:", error)
    sys.exit(1)