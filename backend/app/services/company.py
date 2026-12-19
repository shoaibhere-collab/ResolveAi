"""Company (tenant) service.

A company is the tenant root, so these functions are not company-scoped.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company
from app.schemas.company import CompanyCreate, CompanyUpdate
from app.services.base import (
    add_and_commit,
    apply_update,
    commit,
    delete_and_commit,
    fetch_all,
    get_scoped,
    pagination,
)
from app.services.errors import ConflictError


def create_company(session: Session, payload: CompanyCreate) -> Company:
    """Create a company. The slug must be unique."""
    slug_taken = session.scalar(select(Company.id).where(Company.slug == payload.slug))
    if slug_taken is not None:
        raise ConflictError(f"A company with slug {payload.slug!r} already exists.")
    return add_and_commit(session, Company(**payload.model_dump()))


def get_company(session: Session, company_id: UUID) -> Company:
    """Return one company or raise :class:`NotFoundError`."""
    return get_scoped(session, Company, company_id, "Company")


def list_companies(
    session: Session,
    *,
    is_active: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[Company]:
    """List companies, newest first."""
    limit, offset = pagination(limit, offset)
    statement = select(Company).order_by(Company.created_at.desc(), Company.id)
    if is_active is not None:
        statement = statement.where(Company.is_active == is_active)
    return fetch_all(session, statement.limit(limit).offset(offset))


def update_company(
    session: Session, company_id: UUID, payload: CompanyUpdate
) -> Company:
    """Change a company. A new slug must stay unique."""
    company = get_company(session, company_id)
    values = payload.model_dump(exclude_unset=True)
    new_slug = values.get("slug")
    if new_slug is not None and new_slug != company.slug:
        slug_taken = session.scalar(
            select(Company.id).where(Company.slug == new_slug)
        )
        if slug_taken is not None:
            raise ConflictError(f"A company with slug {new_slug!r} already exists.")
    apply_update(company, values)
    commit(session)
    session.refresh(company)
    return company


def delete_company(session: Session, company_id: UUID) -> None:
    """Delete a company and, by cascade, all of its tenant data."""
    delete_and_commit(session, get_company(session, company_id))
