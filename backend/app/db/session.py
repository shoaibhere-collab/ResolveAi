"""Database engine and session dependency.

One engine is created per process on first use, backed by SQLAlchemy's
connection pool. Nothing here opens a connection at import time, so the API can
start even when the database is temporarily unreachable.

Sessions are synchronous: FastAPI runs sync dependencies and endpoints in its
threadpool, and psycopg's async mode is not compatible with Windows' default
Proactor event loop.
"""

from collections.abc import Iterator
from time import perf_counter

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine(settings: Settings | None = None) -> Engine:
    """Return the process-wide engine, creating it on first use."""
    global _engine
    if _engine is None:
        settings = settings or get_settings()
        _engine = create_engine(
            settings.database_url,
            echo=settings.db_echo,
            pool_pre_ping=settings.db_pool_pre_ping,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_recycle=settings.db_pool_recycle_seconds,
            connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
        )
    return _engine


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return the process-wide session factory, creating it on first use."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(settings),
            class_=Session,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped :class:`Session`.

    The session is rolled back if the request raises; callers commit
    explicitly when they intend to persist changes.
    """
    factory = get_session_factory()
    with factory() as session:
        try:
            yield session
        except Exception:
            session.rollback()
            raise


def check_database_connection() -> float:
    """Open a connection and run ``SELECT 1``.

    Returns the round-trip latency in milliseconds. Raises the underlying
    SQLAlchemy/psycopg error when the database cannot be reached or rejects
    the query, so callers report a real failure instead of a fake success.
    """
    started = perf_counter()
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
    return (perf_counter() - started) * 1000


def dispose_engine() -> None:
    """Close pooled connections and allow a new engine to be created."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
