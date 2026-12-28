"""Relevance filtering/ranking for ingested news articles."""
from __future__ import annotations

from news.models import Article

DEFAULT_KEYWORDS: tuple[str, ...] = (
    "fed",
    "rate cut",
    "rate hike",
    "interest rate",
    "inflation",
    "cpi",
    "jobs report",
    "unemployment",
    "gdp",
    "recession",
    "oil",
    "gold",
    "opec",
    "earnings",
    "s&p 500",
    "nasdaq",
    "dow jones",
    "treasury",
    "yield",
)


def rank_by_relevance(
    articles: list[Article],
    watchlist_symbols: list[str] | None = None,
    keywords: tuple[str, ...] = DEFAULT_KEYWORDS,
    limit: int = 10,
) -> list[Article]:
    """Filter and rank articles by relevance to the watchlist and market-moving keywords.

    An article is considered relevant if its title or summary mentions a
    watchlist symbol or one of the configured keywords (case-insensitive).
    Relevant articles are returned in their original (newest-first) order,
    truncated to `limit`; this keeps the LLM prompt focused on
    market-moving news rather than being flooded with irrelevant stories.
    """
    watchlist_symbols = watchlist_symbols or []
    needles = [symbol.lower() for symbol in watchlist_symbols] + [keyword.lower() for keyword in keywords]

    relevant: list[Article] = []
    for article in articles:
        haystack = f"{article.title} {article.summary}".lower()
        if any(needle in haystack for needle in needles):
            relevant.append(article)
        if len(relevant) >= limit:
            break

    return relevant
