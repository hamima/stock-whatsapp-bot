"""Canonical macro symbol identifiers and their per-provider mappings.

Plain stock/ETF tickers (e.g. "AAPL") are passed through unchanged to every
provider. The macro symbols below (commodities and indices) need provider-
specific translation since Finnhub, Alpha Vantage, and Yahoo Finance each use
different conventions for the same underlying instrument.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MacroSymbol:
    """A macro (commodity/index) symbol with its label and per-provider tickers."""

    canonical: str
    label: str
    finnhub_symbol: str | None
    alphavantage_symbol: str | None
    alphavantage_function: str | None
    yahoo_symbol: str


GOLD = MacroSymbol(
    canonical="GOLD",
    label="Gold",
    finnhub_symbol="OANDA:XAU_USD",
    alphavantage_symbol="XAU",
    alphavantage_function="CURRENCY_EXCHANGE_RATE",
    yahoo_symbol="GC=F",
)

WTI_CRUDE = MacroSymbol(
    canonical="WTI_CRUDE",
    label="Crude Oil (WTI)",
    finnhub_symbol="OANDA:WTICO_USD",
    alphavantage_symbol=None,
    alphavantage_function="WTI",
    yahoo_symbol="CL=F",
)

SP500 = MacroSymbol(
    canonical="SP500",
    label="S&P 500",
    finnhub_symbol="^GSPC",
    alphavantage_symbol="SPY",
    alphavantage_function="GLOBAL_QUOTE",
    yahoo_symbol="^GSPC",
)

NASDAQ100 = MacroSymbol(
    canonical="NASDAQ100",
    label="Nasdaq 100",
    finnhub_symbol="^NDX",
    alphavantage_symbol="QQQ",
    alphavantage_function="GLOBAL_QUOTE",
    yahoo_symbol="^NDX",
)

DOW_JONES = MacroSymbol(
    canonical="DOW_JONES",
    label="Dow Jones",
    finnhub_symbol="^DJI",
    alphavantage_symbol="DIA",
    alphavantage_function="GLOBAL_QUOTE",
    yahoo_symbol="^DJI",
)

VIX = MacroSymbol(
    canonical="VIX",
    label="VIX",
    finnhub_symbol="^VIX",
    alphavantage_symbol=None,
    alphavantage_function=None,
    yahoo_symbol="^VIX",
)

DEFAULT_MACRO_SYMBOLS: tuple[MacroSymbol, ...] = (GOLD, WTI_CRUDE, SP500, NASDAQ100, DOW_JONES, VIX)

_BY_CANONICAL: dict[str, MacroSymbol] = {symbol.canonical: symbol for symbol in DEFAULT_MACRO_SYMBOLS}


def get_macro_symbol(canonical: str) -> MacroSymbol | None:
    """Return the `MacroSymbol` for a canonical identifier, or None if it isn't a known macro symbol."""
    return _BY_CANONICAL.get(canonical.upper())
