"""Finnhub market data provider client."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx

from providers.base import MarketDataUnavailableError, Quote
from providers.symbols import get_macro_symbol

logger = logging.getLogger(__name__)

_BASE_URL = "https://finnhub.io/api/v1"


class FinnhubProvider:
    """Fetches quotes from the Finnhub API.

    Covers plain equity tickers natively; macro symbols are translated via
    `providers.symbols` to Finnhub's OANDA-prefixed forex/CFD tickers or
    index tickers where Finnhub supports them.
    """

    name = "finnhub"

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._client = client or httpx.Client(base_url=_BASE_URL, timeout=10.0)

    def get_quote(self, symbol: str) -> Quote:
        finnhub_symbol = self._resolve_symbol(symbol)
        if finnhub_symbol is None:
            raise MarketDataUnavailableError(f"Finnhub does not support macro symbol '{symbol}'")

        try:
            response = self._client.get("/quote", params={"symbol": finnhub_symbol, "token": self._api_key})
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise MarketDataUnavailableError(f"Finnhub request failed for '{symbol}': {exc}") from exc

        price = data.get("c")
        previous_close = data.get("pc")
        if not price or not previous_close:
            raise MarketDataUnavailableError(f"Finnhub returned no data for '{symbol}'")

        change_percent = (price - previous_close) / previous_close * 100
        return Quote(
            symbol=symbol.upper(),
            price=price,
            previous_close=previous_close,
            change_percent=change_percent,
            as_of=datetime.now(timezone.utc),
            source=self.name,
        )

    @staticmethod
    def _resolve_symbol(symbol: str) -> str | None:
        """Translate a canonical macro symbol to Finnhub's ticker, or pass plain tickers through."""
        macro = get_macro_symbol(symbol)
        if macro is not None:
            return macro.finnhub_symbol
        return symbol.upper()
