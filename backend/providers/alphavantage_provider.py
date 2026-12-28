"""Alpha Vantage market data provider client."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx

from providers.base import MarketDataUnavailableError, Quote
from providers.symbols import MacroSymbol, get_macro_symbol

logger = logging.getLogger(__name__)

_BASE_URL = "https://www.alphavantage.co/query"


class AlphaVantageProvider:
    """Fetches quotes from the Alpha Vantage API.

    Used primarily as the fallback for commodities Finnhub doesn't cover
    well (e.g. WTI crude via Alpha Vantage's dedicated commodity endpoint),
    and as a secondary source for equities/ETFs via `GLOBAL_QUOTE`.
    """

    name = "alphavantage"

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._client = client or httpx.Client(base_url=_BASE_URL, timeout=10.0)

    def get_quote(self, symbol: str) -> Quote:
        macro = get_macro_symbol(symbol)
        if macro is not None:
            return self._get_macro_quote(symbol, macro)
        return self._get_equity_quote(symbol, symbol.upper())

    def _get_macro_quote(self, canonical_symbol: str, macro: MacroSymbol) -> Quote:
        if macro.alphavantage_function == "GLOBAL_QUOTE" and macro.alphavantage_symbol:
            return self._get_equity_quote(canonical_symbol, macro.alphavantage_symbol)
        if macro.alphavantage_function in {"WTI", "BRENT", "NATURAL_GAS"}:
            return self._get_commodity_quote(canonical_symbol, macro.alphavantage_function)
        raise MarketDataUnavailableError(f"Alpha Vantage does not support macro symbol '{canonical_symbol}'")

    def _get_equity_quote(self, canonical_symbol: str, av_symbol: str) -> Quote:
        try:
            response = self._client.get(
                "", params={"function": "GLOBAL_QUOTE", "symbol": av_symbol, "apikey": self._api_key}
            )
            response.raise_for_status()
            payload = response.json().get("Global Quote", {})
        except httpx.HTTPError as exc:
            raise MarketDataUnavailableError(f"Alpha Vantage request failed for '{canonical_symbol}': {exc}") from exc

        try:
            price = float(payload["05. price"])
            previous_close = float(payload["08. previous close"])
        except (KeyError, ValueError) as exc:
            raise MarketDataUnavailableError(
                f"Alpha Vantage returned no usable data for '{canonical_symbol}'"
            ) from exc

        change_percent = (price - previous_close) / previous_close * 100
        return Quote(
            symbol=canonical_symbol.upper(),
            price=price,
            previous_close=previous_close,
            change_percent=change_percent,
            as_of=datetime.now(timezone.utc),
            source=self.name,
        )

    def _get_commodity_quote(self, canonical_symbol: str, function: str) -> Quote:
        try:
            response = self._client.get("", params={"function": function, "interval": "daily", "apikey": self._api_key})
            response.raise_for_status()
            points = response.json().get("data", [])
        except httpx.HTTPError as exc:
            raise MarketDataUnavailableError(f"Alpha Vantage request failed for '{canonical_symbol}': {exc}") from exc

        if len(points) < 2:
            raise MarketDataUnavailableError(f"Alpha Vantage returned insufficient data for '{canonical_symbol}'")

        try:
            price = float(points[0]["value"])
            previous_close = float(points[1]["value"])
        except (KeyError, ValueError) as exc:
            raise MarketDataUnavailableError(
                f"Alpha Vantage returned no usable data for '{canonical_symbol}'"
            ) from exc

        change_percent = (price - previous_close) / previous_close * 100
        return Quote(
            symbol=canonical_symbol.upper(),
            price=price,
            previous_close=previous_close,
            change_percent=change_percent,
            as_of=datetime.now(timezone.utc),
            source=self.name,
        )
