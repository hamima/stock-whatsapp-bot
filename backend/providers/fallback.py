"""Fallback-chain market data provider combining multiple sources with caching."""
from __future__ import annotations

import logging

from providers.base import MarketDataProvider, MarketDataUnavailableError, Quote
from providers.cache import QuoteCache

logger = logging.getLogger(__name__)


class FallbackMarketDataProvider:
    """Tries each configured provider in order, returning the first successful quote.

    Wraps the attempt in a short-lived cache so repeated lookups for the
    same symbol within a brief generation, alert poll, or burst of on-demand
    commands don't hit the underlying APIs more than necessary.
    """

    name = "fallback"

    def __init__(self, providers: list[MarketDataProvider], cache: QuoteCache | None = None) -> None:
        if not providers:
            raise ValueError("FallbackMarketDataProvider requires at least one provider")
        self._providers = providers
        self._cache = cache or QuoteCache()

    def get_quote(self, symbol: str) -> Quote:
        """Return a quote for `symbol`, trying each provider in order until one succeeds.

        Raises `MarketDataUnavailableError` only if every configured
        provider failed to serve the symbol.
        """
        cached = self._cache.get(symbol)
        if cached is not None:
            return cached

        errors: list[str] = []
        for provider in self._providers:
            try:
                quote = provider.get_quote(symbol)
            except MarketDataUnavailableError as exc:
                logger.warning("Provider '%s' could not serve '%s': %s", provider.name, symbol, exc)
                errors.append(f"{provider.name}: {exc}")
                continue
            self._cache.set(symbol, quote)
            return quote

        raise MarketDataUnavailableError(f"All providers failed for '{symbol}': " + "; ".join(errors))
