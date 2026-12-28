"""Shared dependencies for command handlers."""
from __future__ import annotations

from dataclasses import dataclass

from llm.claude_client import ClaudeClient
from news.rss_fetcher import RssFetcher
from providers.base import MarketDataProvider


@dataclass
class CommandContext:
    """Bundles the shared, stateful dependencies every command handler needs."""

    market_data: MarketDataProvider
    news_fetcher: RssFetcher
    llm_client: ClaudeClient
