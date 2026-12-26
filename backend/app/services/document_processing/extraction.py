"""Safe text extraction for the supported document formats."""

from dataclasses import dataclass
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument

from .cleaning import clean_text


class ProcessingExtractionError(Exception):
    """Base class for safe, user-facing extraction failures."""

    code = "extraction_failed"


class EncryptedDocumentError(ProcessingExtractionError):
    """Raised when a PDF requires a password."""

    code = "encrypted_document"


class NoExtractableTextError(ProcessingExtractionError):
    """Raised when a valid file contains no usable text."""

    code = "no_extractable_text"


@dataclass(frozen=True)
class ExtractedSegment:
    """Clean text and source metadata for one logical source segment."""

    text: str
    metadata: dict[str, int | str | None]


@dataclass(frozen=True)
class ExtractedDocument:
    """Extraction result before LlamaIndex node creation."""

    segments: tuple[ExtractedSegment, ...]
    character_count: int


def _finish(segments: list[ExtractedSegment]) -> ExtractedDocument:
    usable = [segment for segment in segments if segment.text]
    if not usable:
        raise NoExtractableTextError(
            "No extractable text was found. Scanned documents require OCR, which is not enabled."
        )
    return ExtractedDocument(
        segments=tuple(usable),
        character_count=sum(len(segment.text) for segment in usable),
    )


def extract_pdf(path: Path) -> ExtractedDocument:
    """Extract text page by page while preserving one-based page numbers."""

    segments: list[ExtractedSegment] = []
    try:
        with pymupdf.open(path) as pdf:
            if pdf.needs_pass:
                raise EncryptedDocumentError(
                    "This PDF is password-protected and cannot be processed."
                )
            for page_number, page in enumerate(pdf, start=1):
                text = clean_text(page.get_text("text"))
                if text:
                    segments.append(
                        ExtractedSegment(text, {"page_number": page_number})
                    )
    except EncryptedDocumentError:
        raise
    except Exception as exc:
        raise ProcessingExtractionError(
            "The PDF could not be read safely."
        ) from exc
    return _finish(segments)


def extract_docx(path: Path) -> ExtractedDocument:
    """Extract DOCX paragraphs and tables in document-body order."""

    try:
        document = DocxDocument(path)
        paragraphs = {id(item._p): item for item in document.paragraphs}
        tables = {id(item._tbl): item for item in document.tables}
        segments: list[ExtractedSegment] = []
        paragraph_index = 0
        table_index = 0
        for child in document.element.body.iterchildren():
            if id(child) in paragraphs:
                paragraph = paragraphs[id(child)]
                text = clean_text(paragraph.text)
                if text:
                    segments.append(
                        ExtractedSegment(
                            text,
                            {
                                "page_number": None,
                                "paragraph_index": paragraph_index,
                                "style": paragraph.style.name if paragraph.style else None,
                            },
                        )
                    )
                paragraph_index += 1
            elif id(child) in tables:
                table = tables[id(child)]
                rows = [
                    " | ".join(clean_text(cell.text) for cell in row.cells)
                    for row in table.rows
                ]
                text = clean_text("\n".join(row for row in rows if row))
                if text:
                    segments.append(
                        ExtractedSegment(
                            text,
                            {"page_number": None, "table_index": table_index},
                        )
                    )
                table_index += 1
    except ProcessingExtractionError:
        raise
    except Exception as exc:
        raise ProcessingExtractionError(
            "The DOCX document could not be read safely."
        ) from exc
    return _finish(segments)


def extract_txt(path: Path) -> ExtractedDocument:
    """Read UTF-8 text without lossy replacement of invalid bytes."""

    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ProcessingExtractionError(
            "The TXT document is not valid UTF-8 text."
        ) from exc
    if "\x00" in text:
        raise ProcessingExtractionError("The TXT document contains binary data.")
    return _finish(
        [ExtractedSegment(clean_text(text), {"page_number": None})]
    )


def extract_document(path: Path, file_type: str) -> ExtractedDocument:
    """Dispatch extraction by the validated document type."""

    if file_type == "PDF":
        return extract_pdf(path)
    if file_type == "DOCX":
        return extract_docx(path)
    if file_type == "TXT":
        return extract_txt(path)
    raise ProcessingExtractionError("The document type is not supported for processing.")
