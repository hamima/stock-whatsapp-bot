"""Shared pytest fixtures."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from db.models import Base


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Provide a Session backed by a fresh in-memory SQLite database per test.

    This fixture is intentionally independent of `config.settings` / `db.session`
    so repository unit tests never need real environment variables or touch
    the application's actual SQLite file.
    """
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, future=True)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
