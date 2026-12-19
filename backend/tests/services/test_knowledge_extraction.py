"""Tests for file text extraction and chunk splitting."""

import pytest

from app.services.knowledge_extraction import (
    EmptyDocumentError,
    ExtractionError,
    extract_text,
    split_into_chunks,
)
from tests.support.files import make_pdf, text_file


def test_extract_txt_strips_bom_and_outer_space() -> None:
    data = "\ufeffRefund policy: 30 days.\n".encode("utf-8")

    assert extract_text(".txt", data) == "Refund policy: 30 days."


def test_extract_legacy_text_encoding() -> None:
    assert extract_text(".txt", "Caf\u00e9".encode("cp1252")) == "Caf\u00e9"


def test_extract_pdf_text() -> None:
    text = extract_text(".pdf", make_pdf("Refunds within thirty days."))

    assert "Refunds within thirty days." in text


def test_empty_txt_is_rejected() -> None:
    with pytest.raises(EmptyDocumentError):
        extract_text(".txt", b"   \n\t ")


def test_empty_file_is_rejected() -> None:
    with pytest.raises(EmptyDocumentError):
        extract_text(".txt", b"")


def test_corrupt_pdf_raises_extraction_error() -> None:
    with pytest.raises(ExtractionError):
        extract_text(".pdf", b"%PDF-1.4\nthis is not a pdf")


def test_unsupported_extension_is_rejected() -> None:
    with pytest.raises(ExtractionError):
        extract_text(".docx", text_file("Text"))


def test_split_short_text_returns_one_chunk() -> None:
    assert split_into_chunks("Short text", chunk_size=100, overlap=10) == [
        "Short text"
    ]


def test_split_creates_bounded_overlapping_chunks() -> None:
    text = " ".join(f"word{index}" for index in range(400))

    chunks = split_into_chunks(text, chunk_size=200, overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)
    # The end of one chunk is repeated at the start of the next one.
    assert chunks[0][-20:] in chunks[1]
    assert len(set(chunks)) == len(chunks)


def test_split_empty_text_returns_no_chunks() -> None:
    assert split_into_chunks("   ") == []


def test_split_rejects_bad_overlap() -> None:
    with pytest.raises(ValueError):
        split_into_chunks("Text", chunk_size=100, overlap=100)
