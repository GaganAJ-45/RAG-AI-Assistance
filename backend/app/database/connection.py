"""Lazy SQLAlchemy engine and request-scoped session dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from ..core.config import require_database_url

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Create the engine only when a database operation is requested."""

    global _engine
    if _engine is None:
        _engine = create_engine(
            require_database_url(),
            pool_pre_ping=True,
            hide_parameters=True,
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the shared session factory."""

    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """Yield one database session per request and always close it."""

    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def reset_connection_state() -> None:
    """Reset lazy connection state for isolated tests or process reconfiguration."""

    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
