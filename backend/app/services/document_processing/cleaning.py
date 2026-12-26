"""Conservative text normalization that preserves meaningful content."""

import re
import unicodedata


def clean_text(value: str) -> str:
    """Normalize line endings and whitespace without altering punctuation or numbers."""

    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    normalized = "".join(
        character
        for character in normalized
        if character in {"\n", "\t"}
        or unicodedata.category(character) != "Cc"
    )
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
