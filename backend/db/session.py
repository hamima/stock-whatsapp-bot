"""SQLite engine and session management.

The engine is created lazily (on first use) rather than at import time, so
this module can be imported safely in contexts where `Settings` is not yet
configured (e.g. before `.env` is loaded, or during partial test setups).
"""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config.settings import get_settings
from db.models import Base


@lru_cache
def get_engine() -> Engine:
    """Create (once) and return the SQLAlchemy engine for the configured SQLite file.

    `check_same_thread=False` is required because the engine is shared
    between FastAPI request handlers and APScheduler's background threads;
    SQLAlchemy's own connection pooling keeps concurrent access safe.
    """
    settings = get_settings()
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        f"sqlite:///{settings.database_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )


def get_session_factory() -> sessionmaker[Session]:
    """Return a session factory bound to the lazily-created engine."""
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    """Create all tables that do not yet exist. Called once at application startup."""
    Base.metadata.create_all(bind=get_engine())


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of database operations.

    Usage:
        with get_session() as session:
            ...

    Commits on success, rolls back on exception, and always closes the session.
    """
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
