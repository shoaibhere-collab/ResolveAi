"""Knowledge document request and response schemas."""

from enum import StrEnum
from typing import Annotated
from urllib.parse import urlparse
from uuid import UUID

from pydantic import Field, StringConstraints, field_validator

from app.schemas.common import Body, Name, ORMModel, TimestampedRead

SourceURL = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)
]


class DocumentStatus(StrEnum):
    """Statuses allowed by the knowledge_documents table check constraint."""

    PENDING = "pending"
    INDEXED = "indexed"
    FAILED = "failed"


class _SourceURLMixin(ORMModel):
    """Reject source URLs that are not absolute HTTP(S) addresses."""

    @field_validator("source_url", check_fields=False)
    @classmethod
    def _check_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("source_url must be an absolute http or https URL")
        return value


class KnowledgeDocumentCreate(_SourceURLMixin):
    """Payload to create a knowledge document with inline text."""

    title: Name = Field(description="Title, unique inside the company.")
    content: Body
    source_url: SourceURL | None = None
    status: DocumentStatus = DocumentStatus.PENDING


class KnowledgeDocumentUpload(_SourceURLMixin):
    """Optional form fields sent with an uploaded file."""

    title: Name | None = None
    source_url: SourceURL | None = None


class KnowledgeDocumentUpdate(_SourceURLMixin):
    """Payload to change a knowledge document. Omitted fields stay unchanged."""

    title: Name | None = None
    content: Body | None = None
    source_url: SourceURL | None = None
    status: DocumentStatus | None = None


class KnowledgeDocumentRead(TimestampedRead):
    """A stored knowledge document.

    ``content`` is set only for documents created with inline text. An uploaded
    file keeps its bytes on disk and its text in chunks, so ``chunk_count``
    describes the indexed text.
    """

    company_id: UUID
    title: str
    content: str | None
    source_url: str | None
    status: DocumentStatus
    original_filename: str | None
    content_type: str | None
    file_size: int | None
    chunk_count: int
    error_message: str | None
