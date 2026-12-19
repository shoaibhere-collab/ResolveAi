"""Company member endpoints.

The Inbox uses this list to show customer and agent names, and to offer the
agents that an owner or admin can assign. Only members of the caller's company
are ever returned.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user
from app.db.session import get_db
from app.schemas.common import Page
from app.schemas.user import UserRead
from app.services import user as user_service
from app.services.base import pagination
from app.services.errors import DatabaseError

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "",
    response_model=Page[UserRead],
    summary="List company members",
    responses={
        401: {"description": "Missing or invalid access token."},
        503: {"description": "Database unavailable."},
    },
)
def list_users(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Page[UserRead]:
    """List the members of the caller's company, newest first."""
    effective_limit, effective_offset = pagination(limit, offset)
    try:
        users = user_service.list_users(
            session,
            current.company.id,
            limit=effective_limit,
            offset=effective_offset,
        )
        total = user_service.count_users(session, current.company.id)
    except DatabaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The database operation failed.",
        ) from exc

    return Page[UserRead](
        items=[UserRead.model_validate(user) for user in users],
        total=total,
        limit=effective_limit,
        offset=effective_offset,
    )
