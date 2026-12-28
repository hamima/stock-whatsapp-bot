"""A simple short-lived, in-memory TTL cache for market data quotes.

Not persisted across process restarts: it only exists to avoid redundant
provider calls within a short window (e.g. a brief generation that looks up
the same macro symbols repeatedly, or an intraday alert poll overlapping
with an on-demand /price command).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from providers.base import Quote

DEFAULT_TTL_SECONDS = 60.0


@dataclass
class _CacheEntry:
    quote: Quote
    expires_at: float


class QuoteCache:
    """An in-memory, per-symbol TTL cache for `Quote` objects."""

    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS) -> None:
        self._ttl_seconds = ttl_seconds
        self._entries: dict[str, _CacheEntry] = {}

    def get(self, symbol: str) -> Quote | None:
        """Return a cached quote for `symbol` if it hasn't expired, else None."""
        key = symbol.upper()
        entry = self._entries.get(key)
        if entry is None:
            return None
        if time.monotonic() >= entry.expires_at:
            del self._entries[key]
            return None
        return entry.quote

    def set(self, symbol: str, quote: Quote) -> None:
        """Cache a quote for `symbol` for the configured TTL."""
        self._entries[symbol.upper()] = _CacheEntry(
            quote=quote, expires_at=time.monotonic() + self._ttl_seconds
        )

    def clear(self) -> None:
        """Remove all cached entries (mainly useful for tests)."""
        self._entries.clear()
