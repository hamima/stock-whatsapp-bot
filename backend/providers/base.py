"""Common types and interface shared by all market data providers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Quote:
    """A single point-in-time price quote for a symbol."""

    symbol: str
    price: float
    previous_close: float
    change_percent: float
    as_of: datetime
    source: str


class MarketDataUnavailableError(Exception):
    """Raised when a provider cannot return a quote for a symbol.

    Covers "symbol not supported by this provider", rate limiting, and
    network/parsing failures alike - callers (the fallback chain) only need
    to know "this provider couldn't do it, try the next one".
    """


class MarketDataProvider(Protocol):
    """Interface every market data provider client must implement."""

    name: str

    def get_quote(self, symbol: str) -> Quote:
        """Return the current quote for `symbol`.

        `symbol` may be a plain ticker (e.g. "AAPL") or a canonical macro
        identifier (e.g. "GOLD", "SP500") - implementations are responsible
        for translating macro identifiers to their own API's conventions via
        `providers.symbols.get_macro_symbol`.

        Raises `MarketDataUnavailableError` if this provider cannot serve
        the request for any reason.
        """
        ...
