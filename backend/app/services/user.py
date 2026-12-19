"""User service. Every function is scoped to one company."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.user import UserCreate, UserRole, UserUpdate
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
from app.services.errors import ConflictError, DatabaseError


def _email_taken(
    session: Session,
    company_id: UUID,
    email: str,
    *,
    exclude_id: UUID | None = None,
) -> bool:
    statement = select(User.id).where(
        User.company_id == company_id, User.email == email
    )
    if exclude_id is not None:
        statement = statement.where(User.id != exclude_id)
    return session.scalar(statement) is not None


def create_user(session: Session, company_id: UUID, payload: UserCreate) -> User:
    """Create a user in one company. Emails are unique inside a company."""
    get_company(session, company_id)
    if _email_taken(session, company_id, payload.email):
        raise ConflictError(
            f"A user with email {payload.email!r} already exists in this company."
        )
    user = User(company_id=company_id, **payload.model_dump())
    return add_and_commit(session, user)


def get_user(session: Session, company_id: UUID, user_id: UUID) -> User:
    """Return one user of this company, or raise ``NotFoundError``."""
    return get_scoped(session, User, user_id, "User", company_id=company_id)


def get_user_by_email(
    session: Session, company_id: UUID, email: str
) -> User | None:
    """Return a user with this email inside the company, if any."""
    try:
        return session.scalar(
            select(User).where(
                User.company_id == company_id, User.email == email.strip().lower()
            )
        )
    except SQLAlchemyError as exc:
        raise DatabaseError("The database read failed.") from exc


def list_users(
    session: Session,
    company_id: UUID,
    *,
    role: UserRole | None = None,
    is_active: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[User]:
    """List users of one company, newest first."""
    limit, offset = pagination(limit, offset)
    statement = (
        select(User)
        .where(User.company_id == company_id)
        .order_by(User.created_at.desc(), User.id)
    )
    if role is not None:
        statement = statement.where(User.role == role)
    if is_active is not None:
        statement = statement.where(User.is_active == is_active)
    return fetch_all(session, statement.limit(limit).offset(offset))


def count_users(
    session: Session,
    company_id: UUID,
    *,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> int:
    """Count the users of one company that match the filters."""
    statement = select(User.id).where(User.company_id == company_id)
    if role is not None:
        statement = statement.where(User.role == role)
    if is_active is not None:
        statement = statement.where(User.is_active == is_active)
    return count_rows(session, statement)


def update_user(
    session: Session, company_id: UUID, user_id: UUID, payload: UserUpdate
) -> User:
    """Change a user of this company."""
    user = get_user(session, company_id, user_id)
    values = payload.model_dump(exclude_unset=True)
    new_email = values.get("email")
    if new_email is not None and new_email != user.email:
        if _email_taken(session, company_id, new_email, exclude_id=user_id):
            raise ConflictError(
                f"A user with email {new_email!r} already exists in this company."
            )
    apply_update(user, values)
    commit(session)
    session.refresh(user)
    return user


def delete_user(session: Session, company_id: UUID, user_id: UUID) -> None:
    """Delete a user of this company."""
    delete_and_commit(session, get_user(session, company_id, user_id))
