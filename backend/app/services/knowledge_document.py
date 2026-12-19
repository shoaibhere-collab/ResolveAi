"""Knowledge document service. Every function is scoped to one company.

Uploads keep the original file on disk. Extracted text is split into chunks
that are stored in the database for a future retrieval step. A failed
extraction is recorded on the document, so the caller can see the error.
"""

from __future__ import annotations

import hashlib
import logging
import math
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import KnowledgeChunk, KnowledgeDocument
from app.schemas.knowledge_document import (
    DocumentStatus,
    KnowledgeDocumentCreate,
    KnowledgeDocumentUpdate,
)
from app.services.base import (
    add_and_commit,
    apply_update,
    commit,
    count_rows,
    delete_and_commit,
    fetch_all,
    get_scoped,
    pagination,
)
from app.services.company import get_company
from app.services.errors import (
    ConflictError,
    ValidationError,
)
from app.services.knowledge_extraction import (
    EmptyDocumentError,
    ExtractionError,
    extract_text,
    split_into_chunks,
)
from app.core.config import get_settings
from app.services import embeddings as embeddings_service
from app.services.knowledge_files import (
    remove_stored_file,
    save_upload,
    validate_upload,
)

logger = logging.getLogger(__name__)

# Re-exported so callers and tests can patch embedding generation in one place.
embed_documents = embeddings_service.embed_documents
_real_embed_documents = embeddings_service.embed_documents


def _resolve_embed_documents():
    """Return the embedding function, honoring test patches on either module."""
    local = globals().get("embed_documents")
    module_fn = getattr(embeddings_service, "embed_documents", None)
    for candidate in (local, module_fn):
        if callable(candidate) and candidate is not _real_embed_documents:
            return candidate
    return module_fn if callable(module_fn) else _real_embed_documents


def _embedding_batch_size() -> int:
    try:
        return int(get_settings().embedding_batch_size)
    except Exception:  # pragma: no cover - defensive fallback
        return 16


def _embedding_model() -> str:
    return get_settings().embedding_model


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normalize_vector(vector: Sequence[float]) -> list[float]:
    """Return an L2-normalized copy of ``vector``."""
    values = [float(value) for value in vector]
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return values
    return [value / norm for value in values]


def _title_taken(
    session: Session,
    company_id: UUID,
    title: str,
    *,
    exclude_id: UUID | None = None,
) -> bool:
    statement = select(KnowledgeDocument.id).where(
        KnowledgeDocument.company_id == company_id, KnowledgeDocument.title == title
    )
    if exclude_id is not None:
        statement = statement.where(KnowledgeDocument.id != exclude_id)
    return session.scalar(statement) is not None


def _filtered_statement(
    company_id: UUID,
    *,
    status: DocumentStatus | None = None,
    search: str | None = None,
):
    """Build the company-scoped filter shared by list and count."""
    statement = select(KnowledgeDocument).where(
        KnowledgeDocument.company_id == company_id
    )
    if status is not None:
        statement = statement.where(KnowledgeDocument.status == status)
    if search:
        statement = statement.where(
            KnowledgeDocument.title.ilike(f"%{search}%")
        )
    return statement


def create_document(
    session: Session, company_id: UUID, payload: KnowledgeDocumentCreate
) -> KnowledgeDocument:
    """Create a document with inline content. Titles are unique in a company."""
    get_company(session, company_id)
    if _title_taken(session, company_id, payload.title):
        raise ConflictError(
            f"A document titled {payload.title!r} already exists in this company."
        )
    document = KnowledgeDocument(company_id=company_id, **payload.model_dump())
    return add_and_commit(session, document)


def upload_document(
    session: Session,
    company_id: UUID,
    *,
    title: str,
    source_url: str | None,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    storage_dir: str | Path,
    max_size: int,
    chunk_size: int,
    chunk_overlap: int,
    embedding_batch_size: int | None = None,
    embedding_model: str | None = None,
) -> KnowledgeDocument:
    """Store an uploaded PDF or TXT file and index its text into chunks.

    Invalid files and documents without text raise ``ValidationError`` before
    anything is stored. A parsing failure stores a ``failed`` document with the
    error message, so the problem stays visible to the company.
    """
    get_company(session, company_id)
    title = title.strip()
    if not title:
        raise ValidationError("The document title must not be blank.")
    if _title_taken(session, company_id, title):
        raise ConflictError(
            f"A document titled {title!r} already exists in this company."
        )

    upload = validate_upload(
        filename=filename,
        content_type=content_type,
        data=data,
        max_size=max_size,
    )

    chunks: list[str] = []
    extraction_error: str | None = None
    try:
        text = extract_text(upload.extension, data)
        chunks = split_into_chunks(
            text, chunk_size=chunk_size, overlap=chunk_overlap
        )
        if not chunks:
            raise EmptyDocumentError(
                "The document contains no extractable text."
            )
    except EmptyDocumentError as exc:
        raise ValidationError(str(exc)) from exc
    except ExtractionError as exc:
        # Keep the file and record why it failed, instead of losing the reason.
        extraction_error = str(exc)

    document = KnowledgeDocument(
        company_id=company_id,
        title=title,
        content=None,
        source_url=source_url,
        status=DocumentStatus.PENDING,
        original_filename=upload.original_filename,
        content_type=upload.content_type,
        file_size=len(data),
        chunk_count=0,
        error_message=None,
    )
    session.add(document)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            f"A document titled {title!r} already exists in this company."
        ) from exc

    try:
        storage_path = save_upload(
            storage_dir,
            company_id=company_id,
            document_id=document.id,
            extension=upload.extension,
            data=data,
        )
    except Exception:
        session.rollback()
        raise
    document.storage_path = storage_path

    if extraction_error is not None:
        document.status = DocumentStatus.FAILED
        document.error_message = extraction_error
    else:
        batch_size = embedding_batch_size or _embedding_batch_size()
        model_name = embedding_model or _embedding_model()
        try:
            vectors: list[list[float]] = []
            embed_fn = _resolve_embed_documents()
            for start in range(0, len(chunks), batch_size):
                batch = chunks[start : start + batch_size]
                batch_vectors = embed_fn(batch)
                if len(batch_vectors) != len(batch):
                    raise ValueError(
                        "Embedding service returned the wrong number of vectors."
                    )
                for vector in batch_vectors:
                    if not isinstance(vector, (list, tuple)) or len(vector) != get_settings().embedding_dim:
                        raise ValueError(
                            "Embedding service returned an invalid vector."
                        )
                vectors.extend(_normalize_vector(vector) for vector in batch_vectors)
            document.chunks = [
                KnowledgeChunk(
                    company_id=company_id,
                    position=position,
                    content=chunk,
                    char_count=len(chunk),
                    embedding=vector,
                    embedding_model=model_name,
                    content_hash=_content_hash(chunk),
                )
                for position, (chunk, vector) in enumerate(zip(chunks, vectors))
            ]
            document.chunk_count = len(chunks)
            document.status = DocumentStatus.INDEXED
        except Exception as exc:
            logger.warning("Knowledge document embedding failed: %s", exc)
            document.chunks = []
            document.chunk_count = 0
            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)

    try:
        commit(session)
    except Exception:
        # The row was rolled back, so its file must not stay behind.
        try:
            remove_stored_file(storage_dir, storage_path)
        except Exception:  # pragma: no cover - best effort cleanup
            logger.warning("Could not remove an orphan knowledge file")
        raise
    session.refresh(document)
    return document


def get_document(
    session: Session, company_id: UUID, document_id: UUID
) -> KnowledgeDocument:
    """Return one document of this company."""
    return get_scoped(
        session,
        KnowledgeDocument,
        document_id,
        "KnowledgeDocument",
        company_id=company_id,
    )


def list_documents(
    session: Session,
    company_id: UUID,
    *,
    status: DocumentStatus | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[KnowledgeDocument]:
    """List documents of one company, newest first."""
    limit, offset = pagination(limit, offset)
    statement = (
        _filtered_statement(company_id, status=status, search=search)
        .order_by(KnowledgeDocument.created_at.desc(), KnowledgeDocument.id)
        .limit(limit)
        .offset(offset)
    )
    return fetch_all(session, statement)


def count_documents(
    session: Session,
    company_id: UUID,
    *,
    status: DocumentStatus | None = None,
    search: str | None = None,
) -> int:
    """Count the documents that ``list_documents`` would return."""
    return count_rows(
        session, _filtered_statement(company_id, status=status, search=search)
    )


def update_document(
    session: Session,
    company_id: UUID,
    document_id: UUID,
    payload: KnowledgeDocumentUpdate,
) -> KnowledgeDocument:
    """Change a document. A new title must stay unique in the company."""
    document = get_document(session, company_id, document_id)
    values = payload.model_dump(exclude_unset=True)
    new_title = values.get("title")
    if new_title is not None and new_title != document.title:
        if _title_taken(session, company_id, new_title, exclude_id=document_id):
            raise ConflictError(
                f"A document titled {new_title!r} already exists in this company."
            )
    apply_update(document, values, nullable=frozenset({"source_url"}))
    commit(session)
    session.refresh(document)
    return document


def delete_document(
    session: Session,
    company_id: UUID,
    document_id: UUID,
    *,
    storage_dir: str | Path | None = None,
) -> None:
    """Delete a document, its chunks and its stored file."""
    document = get_document(session, company_id, document_id)
    storage_path = document.storage_path
    delete_and_commit(session, document)
    if storage_path and storage_dir is not None:
        try:
            remove_stored_file(storage_dir, storage_path)
        except Exception:
            # The row and chunks are already gone. Log the orphan file instead
            # of reporting a failure that would make the caller retry a delete.
            logger.warning("Could not remove a deleted knowledge file")
