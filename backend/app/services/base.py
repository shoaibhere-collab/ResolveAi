"""Helpers shared by the service modules.

Every write runs in the caller's session. A commit failure is rolled back and
re-raised as a service error, so a failed call never leaves a half-written
transaction behind.
"""

from collections.abc import Sequence
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.services.errors import ConflictError, DatabaseError, NotFoundError

T = TypeVar("T", bound=Base)

DEFAULT_LIMIT = 100
MAX_LIMIT = 500


def pagination(limit: int = DEFAULT_LIMIT, offset: int = 0) -> tuple[int, int]:
    """Clamp a page request to safe bounds."""
    return max(1, min(limit, MAX_LIMIT)), max(0, offset)


def commit(session: Session) -> None:
    """Commit the session, turning database errors into service errors."""
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError("The record conflicts with existing data.") from exc
    except SQLAlchemyError as exc:
        session.rollback()
        raise DatabaseError("The database operation failed.") from exc


def add_and_commit(session: Session, instance: T) -> T:
    """Persist a new or changed instance and return it refreshed."""
    session.add(instance)
    commit(session)
    session.refresh(instance)
    return instance


def delete_and_commit(session: Session, instance: T) -> None:
    """Delete an instance and commit."""
    session.delete(instance)
    commit(session)


def fetch_all(session: Session, statement: Select[Any]) -> Sequence[Any]:
    """Run a select and return its scalar rows."""
    try:
        return session.scalars(statement).all()
    except SQLAlchemyError as exc:
        raise DatabaseError("The database read failed.") from exc


def count_rows(session: Session, statement: Select[Any]) -> int:
    """Count the rows a select would return, ignoring its ordering."""
    count_statement = select(func.count()).select_from(
        statement.order_by(None).subquery()
    )
    try:
        return int(session.scalar(count_statement) or 0)
    except SQLAlchemyError as exc:
        raise DatabaseError("The database read failed.") from exc


def get_scoped(
    session: Session,
    model: type[T],
    record_id: UUID,
    entity: str,
    *,
    company_id: UUID | None = None,
) -> T:
    """Load one record, optionally restricted to a company.

    When ``company_id`` is given, a record that exists only in another company
    is reported as missing. This is what enforces tenant isolation.
    """
    try:
        statement = select(model).where(model.id == record_id)  # type: ignore[attr-defined]
        if company_id is not None:
            statement = statement.where(model.company_id == company_id)  # type: ignore[attr-defined]
        instance = session.scalar(statement)
    except SQLAlchemyError as exc:
        raise DatabaseError("The database read failed.") from exc
    if instance is None:
        raise NotFoundError(entity, record_id)
    return instance


def apply_update(
    instance: T,
    values: dict[str, Any],
    *,
    nullable: frozenset[str] = frozenset(),
) -> None:
    """Copy provided values onto a model.

    ``None`` is skipped for non-nullable columns, so a partial update can never
    set a required column to null. Columns in ``nullable`` accept explicit null.
    """
    for field, value in values.items():
        if value is None and field not in nullable:
            continue
        setattr(instance, field, value)
