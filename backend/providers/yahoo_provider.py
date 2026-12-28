"""Yahoo Finance market data provider client (unofficial public endpoint).

Used as the final fallback: no API key required and broad symbol coverage,
but this is an undocumented public endpoint that can change without notice.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx

from providers.base import MarketDataUnavailableError, Quote
from providers.symbols import get_macro_symbol

logger = logging.getLogger(__name__)

_BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart"


class YahooFinanceProvider:
    """Fetches quotes from Yahoo Finance's public (unofficial) chart endpoint."""

    name = "yahoo_finance"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(
            base_url=_BASE_URL,
            timeout=10.0,
            headers={"User-Agent": "Mozilla/5.0 (personal-stock-bot)"},
        )

    def get_quote(self, symbol: str) -> Quote:
        yahoo_symbol = self._resolve_symbol(symbol)

        try:
            response = self._client.get(f"/{yahoo_symbol}")
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPError as exc:
            raise MarketDataUnavailableError(f"Yahoo Finance request failed for '{symbol}': {exc}") from exc

        try:
            meta = payload["chart"]["result"][0]["meta"]
            price = float(meta["regularMarketPrice"])
            previous_close = float(meta.get("previousClose") or meta["chartPreviousClose"])
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise MarketDataUnavailableError(f"Yahoo Finance returned no usable data for '{symbol}'") from exc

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
    def _resolve_symbol(symbol: str) -> str:
        """Translate a canonical macro symbol to Yahoo's ticker, or pass plain tickers through."""
        macro = get_macro_symbol(symbol)
        if macro is not None:
            return macro.yahoo_symbol
        return symbol.upper()
