"""Unit tests for the market data provider fallback chain, cache, and symbol resolution.

These tests use in-process fake providers and pure symbol-resolution logic
only - no live network calls are made, so they run safely in CI.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest

from providers.base import MarketDataUnavailableError, Quote
from providers.cache import QuoteCache
from providers.fallback import FallbackMarketDataProvider
from providers.finnhub_provider import FinnhubProvider
from providers.yahoo_provider import YahooFinanceProvider


def _make_quote(symbol: str, source: str) -> Quote:
    return Quote(
        symbol=symbol,
        price=100.0,
        previous_close=95.0,
        change_percent=5.26,
        as_of=datetime.now(timezone.utc),
        source=source,
    )


class _FakeProvider:
    """A minimal test double implementing the MarketDataProvider protocol."""

    def __init__(self, name: str, *, should_fail: bool = False) -> None:
        self.name = name
        self.should_fail = should_fail
        self.calls: list[str] = []

    def get_quote(self, symbol: str) -> Quote:
        self.calls.append(symbol)
        if self.should_fail:
            raise MarketDataUnavailableError(f"{self.name} is unavailable")
        return _make_quote(symbol, self.name)


class TestFallbackMarketDataProvider:
    def test_uses_first_successful_provider(self) -> None:
        primary = _FakeProvider("primary")
        secondary = _FakeProvider("secondary")
        chain = FallbackMarketDataProvider([primary, secondary], cache=QuoteCache())

        quote = chain.get_quote("AAPL")

        assert quote.source == "primary"
        assert secondary.calls == []

    def test_falls_back_when_primary_fails(self) -> None:
        primary = _FakeProvider("primary", should_fail=True)
        secondary = _FakeProvider("secondary")
        chain = FallbackMarketDataProvider([primary, secondary], cache=QuoteCache())

        quote = chain.get_quote("AAPL")

        assert quote.source == "secondary"
        assert primary.calls == ["AAPL"]
        assert secondary.calls == ["AAPL"]

    def test_raises_when_all_providers_fail(self) -> None:
        primary = _FakeProvider("primary", should_fail=True)
        secondary = _FakeProvider("secondary", should_fail=True)
        chain = FallbackMarketDataProvider([primary, secondary], cache=QuoteCache())

        with pytest.raises(MarketDataUnavailableError):
            chain.get_quote("AAPL")

    def test_second_lookup_hits_cache_not_provider(self) -> None:
        primary = _FakeProvider("primary")
        chain = FallbackMarketDataProvider([primary], cache=QuoteCache())

        chain.get_quote("AAPL")
        chain.get_quote("AAPL")

        assert primary.calls == ["AAPL"]

    def test_requires_at_least_one_provider(self) -> None:
        with pytest.raises(ValueError):
            FallbackMarketDataProvider([])


class TestQuoteCache:
    def test_get_returns_none_when_absent(self) -> None:
        cache = QuoteCache()

        assert cache.get("AAPL") is None

    def test_set_then_get_returns_the_quote(self) -> None:
        cache = QuoteCache()
        quote = _make_quote("AAPL", "primary")

        cache.set("AAPL", quote)

        assert cache.get("aapl") is quote

    def test_entry_expires_after_ttl(self) -> None:
        cache = QuoteCache(ttl_seconds=0.01)
        quote = _make_quote("AAPL", "primary")
        cache.set("AAPL", quote)

        time.sleep(0.02)

        assert cache.get("AAPL") is None


class TestSymbolResolution:
    def test_finnhub_resolves_macro_symbol(self) -> None:
        assert FinnhubProvider._resolve_symbol("GOLD") == "OANDA:XAU_USD"

    def test_finnhub_passes_through_plain_ticker(self) -> None:
        assert FinnhubProvider._resolve_symbol("aapl") == "AAPL"

    def test_yahoo_resolves_macro_symbol(self) -> None:
        assert YahooFinanceProvider._resolve_symbol("SP500") == "^GSPC"

    def test_yahoo_passes_through_plain_ticker(self) -> None:
        assert YahooFinanceProvider._resolve_symbol("tsla") == "TSLA"
