"""Market data provider layer: a unified interface over Finnhub, Alpha Vantage, and Yahoo Finance.

Use `build_default_provider()` to get the application's configured
Finnhub -> Alpha Vantage -> Yahoo Finance fallback chain.
"""
from __future__ import annotations

from config.settings import get_settings
from providers.alphavantage_provider import AlphaVantageProvider
from providers.base import MarketDataProvider, MarketDataUnavailableError, Quote
from providers.cache import QuoteCache
from providers.fallback import FallbackMarketDataProvider
from providers.finnhub_provider import FinnhubProvider
from providers.symbols import DEFAULT_MACRO_SYMBOLS, MacroSymbol, get_macro_symbol
from providers.yahoo_provider import YahooFinanceProvider

__all__ = [
    "MarketDataProvider",
    "MarketDataUnavailableError",
    "Quote",
    "QuoteCache",
    "FallbackMarketDataProvider",
    "FinnhubProvider",
    "AlphaVantageProvider",
    "YahooFinanceProvider",
    "MacroSymbol",
    "DEFAULT_MACRO_SYMBOLS",
    "get_macro_symbol",
    "build_default_provider",
]


def build_default_provider() -> FallbackMarketDataProvider:
    """Build the application's default provider: Finnhub -> Alpha Vantage -> Yahoo Finance."""
    settings = get_settings()
    return FallbackMarketDataProvider(
        providers=[
            FinnhubProvider(api_key=settings.finnhub_api_key),
            AlphaVantageProvider(api_key=settings.alphavantage_api_key),
            YahooFinanceProvider(),
        ]
    )
