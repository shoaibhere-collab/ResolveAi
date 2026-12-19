"""Extract text from uploaded files and split it into retrieval chunks.

Only free, local libraries are used. PDF parsing comes from ``pypdf``; plain
text is decoded directly. No network service is called and no embedding is
created yet.
"""

from __future__ import annotations

import io

from pypdf import PdfReader

TEXT_EXTENSION = ".txt"
PDF_EXTENSION = ".pdf"


class ExtractionError(Exception):
    """The file could not be parsed."""


class EmptyDocumentError(ExtractionError):
    """The file parsed, but it contains no text."""


def _decode_text(data: bytes) -> str:
    """Decode common text encodings without silently dropping bytes."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError as exc:
        raise ExtractionError("The text file encoding is not supported.") from exc


def _extract_pdf(data: bytes, password: str | None = None) -> str:
    """Read every page and join the page text."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            if password is None or not reader.decrypt(password):
                raise ExtractionError("The PDF is password protected.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("The PDF could not be read.") from exc
    return "\n\n".join(pages)


def extract_text(extension: str, data: bytes) -> str:
    """Return the visible text of a PDF or TXT file.

    Raises ``EmptyDocumentError`` when no text is found and
    ``ExtractionError`` when the file cannot be parsed.
    """
    if not data:
        raise EmptyDocumentError("The file is empty.")

    if extension == PDF_EXTENSION:
        text = _extract_pdf(data)
    elif extension == TEXT_EXTENSION:
        text = _decode_text(data)
    else:
        raise ExtractionError("Only PDF and TXT files can be extracted.")

    if not text.strip():
        raise EmptyDocumentError(
            "The document contains no extractable text. "
            "Scanned PDFs need an OCR step, which is not available yet."
        )
    return text.strip()


def split_into_chunks(
    text: str, *, chunk_size: int = 1000, overlap: int = 150
) -> list[str]:
    """Split text into overlapping chunks that end on a natural boundary.

    Each chunk is at most ``chunk_size`` characters. Every later chunk starts
    ``overlap`` characters before the previous one ended, so a sentence split
    across a boundary is still present in one piece.
    """
    text = text.strip()
    if not text:
        return []
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and larger than overlap")
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer a paragraph break, then a line break, then a space. Search
            # only the second half, so a chunk never becomes very short.
            window_start = start + max(1, chunk_size // 2)
            boundary = max(
                text.rfind("\n\n", window_start, end),
                text.rfind("\n", window_start, end),
                text.rfind(" ", window_start, end),
            )
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk and (not chunks or chunk != chunks[-1]):
            chunks.append(chunk)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return chunks
