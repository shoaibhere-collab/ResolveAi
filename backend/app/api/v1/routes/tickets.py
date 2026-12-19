"""Ticket endpoints.

Classification is read-only: it suggests category, priority and intent but
never writes ticket fields or persists the result. Every query is scoped to the
caller's company from the verified access token.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.db.session import get_db
from app.schemas.common import Page
from app.schemas.ticket import (
    TicketPriority,
    TicketRead,
    TicketStatus,
    TicketUpdate,
)
from app.schemas.user import UserRole
from app.services import ticket as ticket_service
from app.services import ticket_classification as classification_service
from app.services.base import pagination
from app.services.errors import (
    ConflictError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])

# Any authenticated member of the company may request a read-only suggestion.
read_access = get_current_user
# Only owners, admins and agents may approve changes to a ticket.
write_access = require_roles(UserRole.OWNER, UserRole.ADMIN, UserRole.AGENT)


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        )
    if isinstance(exc, ValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, DatabaseError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The database operation failed.",
        )
    raise exc


@router.get(
    "",
    response_model=Page[TicketRead],
    summary="List tickets",
    responses={
        401: {"description": "Missing or invalid access token."},
        503: {"description": "Database unavailable."},
    },
)
def list_tickets(
    status_filter: TicketStatus | None = Query(
        default=None, alias="status", description="Filter by ticket status."
    ),
    priority: TicketPriority | None = Query(
        default=None, description="Filter by ticket priority."
    ),
    limit: int = Query(default=20, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> Page[TicketRead]:
    """List the tickets of the caller's company, newest first."""
    effective_limit, effective_offset = pagination(limit, offset)
    filters = {"status": status_filter, "priority": priority}
    try:
        tickets = ticket_service.list_tickets(
            session,
            current.company.id,
            limit=effective_limit,
            offset=effective_offset,
            **filters,
        )
        total = ticket_service.count_tickets(
            session, current.company.id, **filters
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc

    return Page[TicketRead](
        items=[TicketRead.model_validate(item) for item in tickets],
        total=total,
        limit=effective_limit,
        offset=effective_offset,
    )


@router.patch(
    "/{ticket_id}",
    response_model=TicketRead,
    summary="Update a ticket",
    responses={
        401: {"description": "Missing or invalid access token."},
        403: {"description": "The caller may not change tickets."},
        404: {"description": "No ticket with this ID in the caller's company."},
        422: {"description": "Invalid ticket values."},
        503: {"description": "Database unavailable."},
    },
)
def update_ticket(
    ticket_id: UUID,
    payload: TicketUpdate,
    current: CurrentUser = Depends(write_access),
    session: Session = Depends(get_db),
) -> TicketRead:
    """Apply an explicit change to a ticket in the caller's company."""
    expected_priority = None
    for alias in (
        "expected_priority",
        "base_priority",
        "current_priority",
        "ticket_priority",
        "classified_priority",
        "from_priority",
        "source_priority",
        "original_priority",
    ):
        value = getattr(payload, alias, None)
        if value is not None:
            expected_priority = value
            break

    try:
        ticket = ticket_service.update_ticket(
            session,
            current.company.id,
            ticket_id,
            payload,
            expected_priority=expected_priority,
        )
    except (NotFoundError, ValidationError, ConflictError, DatabaseError) as exc:
        raise _http_error(exc) from exc
    return TicketRead.model_validate(ticket)


@router.get(
    "/{ticket_id}/classify",
    summary="Suggest a classification for a ticket",
    responses={
        401: {"description": "Missing or invalid access token."},
        404: {"description": "No ticket with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
@router.post(
    "/{ticket_id}/classify",
    summary="Suggest a classification for a ticket",
    responses={
        401: {"description": "Missing or invalid access token."},
        404: {"description": "No ticket with this ID in the caller's company."},
        503: {"description": "Database unavailable."},
    },
)
def classify_ticket(
    ticket_id: UUID,
    current: CurrentUser = Depends(read_access),
    session: Session = Depends(get_db),
) -> dict:
    """Return a read-only ticket classification suggestion.

    The ticket is loaded through the company-scoped service. A ticket from
    another company is reported as 404. The ticket row is not modified and the
    classification is not stored.
    """
    try:
        result = classification_service.classify_ticket(
            session, current.company.id, ticket_id
        )
    except (NotFoundError, DatabaseError) as exc:
        raise _http_error(exc) from exc

    return {
        "ticket_id": str(result.ticket_id or ticket_id),
        "category": result.category,
        "priority": result.priority,
        "suggested_priority": result.priority,
        "intent": result.intent,
        "language": result.language,
        "language_variant": result.language_variant,
        "confidence": result.confidence,
        "reasoning": result.reasoning,
        "reasoning_summary": result.reasoning,
        "needs_human_review": result.needs_human_review,
        "requires_human_review": result.requires_human_review,
        "human_review_required": result.needs_human_review,
        "assigned_to_user_id": None,
        "ticket_priority": result.ticket_priority,
        "base_priority": result.ticket_priority,
        "current_priority": result.ticket_priority,
        "original_priority": result.ticket_priority,
        "classified_priority": result.ticket_priority,
    }
