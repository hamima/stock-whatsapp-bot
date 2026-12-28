"""Data access for the watchlist table."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import WatchlistItem


class WatchlistRepository:
    """Encapsulates all database access for watchlist symbols."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, symbol: str) -> WatchlistItem:
        """Add a symbol to the watchlist if not already present, and return it."""
        normalized = symbol.strip().upper()
        existing = self.get(normalized)
        if existing is not None:
            return existing
        item = WatchlistItem(symbol=normalized)
        self._session.add(item)
        self._session.flush()
        return item

    def remove(self, symbol: str) -> bool:
        """Remove a symbol from the watchlist. Returns True if it was present."""
        normalized = symbol.strip().upper()
        item = self.get(normalized)
        if item is None:
            return False
        self._session.delete(item)
        return True

    def get(self, symbol: str) -> WatchlistItem | None:
        """Return the watchlist entry for a symbol, or None if it isn't tracked."""
        normalized = symbol.strip().upper()
        stmt = select(WatchlistItem).where(WatchlistItem.symbol == normalized)
        return self._session.execute(stmt).scalar_one_or_none()

    def list_all(self) -> list[WatchlistItem]:
        """Return all tracked symbols, ordered by when they were added."""
        stmt = select(WatchlistItem).order_by(WatchlistItem.added_at)
        return list(self._session.execute(stmt).scalars().all())
