"""Shared test fixtures.

Model tests need a real PostgreSQL server because tenant isolation depends on
composite foreign keys and database constraint errors. The tests run against a
separate database whose name ends in ``_test`` when the configured database
name does not already: ``resolveai`` becomes ``resolveai_test``.

Set ``TEST_DATABASE_URL`` to override the test database. It must also end in
``_test`` so the schema setup can never drop tables in a production database.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.schemas.company import CompanyCreate
from app.schemas.user import UserCreate
from app.services import company as company_service
from app.services import user as user_service

import app.models  # noqa: F401  (registers all models on Base.metadata)
from app.core.config import get_settings
from app.db.base import Base


def _test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        url = make_url(explicit)
    else:
        url = make_url(get_settings().database_url)
    database = url.database or ""
    if not database.endswith("_test"):
        database = f"{database}_test"
    return url.set(database=database).render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def engine():
    """Create the schema once for the session, and drop it afterwards."""
    url = _test_database_url()
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            # KnowledgeChunk stores embeddings with pgvector; make sure the
            # extension exists before creating the schema.
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            connection.commit()
    except Exception as exc:  # pragma: no cover - environment dependent
        engine.dispose()
        pytest.skip(f"PostgreSQL test database unavailable at {url}: {exc}")

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def session(engine):
    """A session wrapped in a transaction that is rolled back after the test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(session):
    """A TestClient whose database dependency uses the test session."""
    application = create_app(get_settings())

    def override_get_db():
        yield session

    application.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(application) as test_client:
            yield test_client
    finally:
        application.dependency_overrides.clear()


@pytest.fixture
def make_company(session: Session):
    """Factory that creates companies through the service layer."""

    def _make(slug: str = "acme"):
        return company_service.create_company(
            session, CompanyCreate(name=slug.title(), slug=slug)
        )

    return _make


@pytest.fixture
def make_user(session: Session):
    """Factory that creates users through the service layer."""

    def _make(company, email: str = "owner@acme.test", role: str = "owner"):
        return user_service.create_user(
            session,
            company.id,
            UserCreate(
                email=email,
                full_name="Test User",
                hashed_password="hashed",
                role=role,
            ),
        )

    return _make
