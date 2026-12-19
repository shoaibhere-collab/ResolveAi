"""Knowledge base endpoints: upload, list, view and delete documents.

The company always comes from the verified access token, never from the
request. A document of another tenant is reported as 404. Every member can
read the knowledge base; only owners and admins can change it.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import KnowledgeDocument
from app.schemas.common import Page
from app.schemas.knowledge_document import (
    DocumentStatus,
    KnowledgeDocumentRead,
    KnowledgeDocumentUpload,
)
from app.schemas.user import UserRole
from app.services import knowledge_document as document_service
from app.services.base import pagination
from app.services.errors import (
    ConflictError,
    DatabaseError,
    NotFoundError,
    StorageError,
    ValidationError,
)

router = APIRouter(prefix="/knowledge-documents", tags=["knowledge base"])

# Every member of the company can read the knowledge base.
read_access = get_current_user
# Uploading and deleting changes company content, so it needs an admin role.
write_access = require_roles(UserRole.OWNER, UserRole.ADMIN)


def _http_error(exc: Exception) -> HTTPException:
    """Translate a service error into the matching HTTP response."""
    if isinstance(exc, NotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        )
    if isinstance(exc, ValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    if isinstance(exc, ConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        )
    if isinstance(exc, StorageError):
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The file could not be stored.",
        )
    if isinstance(exc, DatabaseError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The database operation failed.",
        )
    raise exc


def _read(document: KnowledgeDocument) -> KnowledgeDocumentRead:
    return KnowledgeDocumentRead.model_validate(document)


def _default_title(filename: str | None) -> str:
    """Use the file name without its extension as the default title."""
    stem = PurePosixPath((filename or "").replace("\\", "/")).stem
    stem = " ".join(stem.split()) or "Untitled document"
    return stem[:255]


@router.get(
    "",
    response_model=Page[KnowledgeDocumentRead],
    summary="List knowledge documents",
    responses={
        401: {"description": "Missing or invalid access token."},
        503: {"description": "Database unavailable."},
    },
)
def list_knowledge_documents(
    status_filter: DocumentStatus | None = Query(
        default=None, alias="status", description="Filter by processing status."
    ),
    search: str | None = Query(
        default=None,
        max_length=255,
        description="Case-insensitive match on the document title.",
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> Page[KnowledgeDocumentRead]:
    """List the documents of the caller's company, newest first."""
    effective_limit, effective_offset = pagination(limit, offset)
    try:
        documents = document_service.list_documents(
            session,
            current.company.id,
            status=status_filter,
            search=search,
            limit=effective_limit,
            offset=effective_offset,
        )
        total = document_service.count_documents(
            session,
            current.company.id,
            status=status_filter,
            search=search,
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc

    return Page[KnowledgeDocumentRead](
        items=[_read(item) for item in documents],
        total=total,
        limit=effective_limit,
        offset=effective_offset,
    )


@router.post(
    "",
    response_model=KnowledgeDocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a knowledge document",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not change the knowledge base."},
        409: {"description": "A document with this title already exists."},
        413: {"description": "The file is larger than the configured limit."},
        422: {"description": "The file type is not supported or the file is empty."},
        503: {"description": "Database unavailable."},
    },
)
async def upload_knowledge_document(
    file: UploadFile = File(description="A PDF or TXT file."),
    title: str | None = Form(default=None, max_length=255),
    source_url: str | None = Form(default=None, max_length=2048),
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeDocumentRead:
    """Accept one PDF or TXT file, extract its text and store it in chunks."""
    max_size = settings.knowledge_max_file_size_bytes
    data = await file.read(max_size + 1)
    await file.close()
    if len(data) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"The file must not be larger than {max_size} bytes.",
        )

    try:
        try:
            upload = KnowledgeDocumentUpload(
                title=title.strip() or None if title else None,
                source_url=(source_url or "").strip() or None,
            )
        except PydanticValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=exc.errors(
                    include_url=False,
                    include_context=False,
                    include_input=False,
                ),
            ) from exc
        document = document_service.upload_document(
            session,
            current.company.id,
            title=upload.title or _default_title(file.filename),
            source_url=upload.source_url,
            filename=file.filename,
            content_type=file.content_type,
            data=data,
            storage_dir=settings.knowledge_storage_path,
            max_size=max_size,
            chunk_size=settings.knowledge_chunk_size,
            chunk_overlap=settings.knowledge_chunk_overlap,
            embedding_batch_size=settings.embedding_batch_size,
            embedding_model=settings.embedding_model,
        )
    except (
        NotFoundError,
        ValidationError,
        ConflictError,
        StorageError,
        DatabaseError,
    ) as exc:
        raise _http_error(exc) from exc
    return _read(document)


@router.get(
    "/{document_id}",
    response_model=KnowledgeDocumentRead,
    summary="Get one knowledge document",
    responses={
        401: {"description": "Missing or invalid access token."},
        404: {"description": "No document with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
def get_knowledge_document(
    document_id: UUID,
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> KnowledgeDocumentRead:
    """Return the metadata of one document of the caller's company."""
    try:
        document = document_service.get_document(
            session, current.company.id, document_id
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return _read(document)


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge document",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not change the knowledge base."},
        404: {"description": "No document with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
def delete_knowledge_document(
    document_id: UUID,
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Delete one document, its chunks and its stored file."""
    try:
        document_service.delete_document(
            session,
            current.company.id,
            document_id,
            storage_dir=settings.knowledge_storage_path,
        )
    except (NotFoundError, ValidationError, ConflictError, StorageError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
