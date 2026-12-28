"""Unit tests for the news ingestion layer (RSS fetching and relevance ranking).

`feedparser.parse` is monkeypatched in every RssFetcher test, so no live
network calls are made.
"""
from __future__ import annotations

import feedparser
import pytest

from news.models import Article
from news.relevance import rank_by_relevance
from news.rss_fetcher import RssFetcher


def _fake_parsed(entries: list[dict]) -> feedparser.FeedParserDict:
    parsed = feedparser.FeedParserDict()
    parsed["bozo"] = 0
    parsed["entries"] = [feedparser.FeedParserDict(entry) for entry in entries]
    return parsed


class TestRssFetcher:
    def test_fetch_new_articles_deduplicates_across_calls(self, monkeypatch: pytest.MonkeyPatch) -> None:
        entry = {"title": "Fed cuts rates", "link": "https://example.com/a", "summary": "..."}
        monkeypatch.setattr(feedparser, "parse", lambda url: _fake_parsed([entry]))

        fetcher = RssFetcher(feeds=(("Test Source", "https://example.com/rss"),))

        first = fetcher.fetch_new_articles()
        second = fetcher.fetch_new_articles()

        assert len(first) == 1
        assert first[0].title == "Fed cuts rates"
        assert second == []

    def test_fetch_new_articles_skips_entries_without_link(self, monkeypatch: pytest.MonkeyPatch) -> None:
        entry = {"title": "No link here", "summary": "..."}
        monkeypatch.setattr(feedparser, "parse", lambda url: _fake_parsed([entry]))

        fetcher = RssFetcher(feeds=(("Test Source", "https://example.com/rss"),))

        assert fetcher.fetch_new_articles() == []

    def test_fetch_new_articles_handles_feed_failure_gracefully(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _raise(url: str) -> feedparser.FeedParserDict:
            raise RuntimeError("network error")

        monkeypatch.setattr(feedparser, "parse", _raise)

        fetcher = RssFetcher(feeds=(("Broken Source", "https://example.com/rss"),))

        assert fetcher.fetch_new_articles() == []


class TestRankByRelevance:
    def test_filters_out_irrelevant_articles(self) -> None:
        articles = [
            Article(title="Local bakery wins award", link="l1", source="s", published_at=None, summary=""),
            Article(title="Fed signals rate cut", link="l2", source="s", published_at=None, summary=""),
        ]

        ranked = rank_by_relevance(articles)

        assert [a.link for a in ranked] == ["l2"]

    def test_matches_watchlist_symbol_case_insensitively(self) -> None:
        articles = [
            Article(title="AAPL unveils new flagship phone", link="l1", source="s", published_at=None, summary=""),
        ]

        ranked = rank_by_relevance(articles, watchlist_symbols=["aapl"])

        assert [a.link for a in ranked] == ["l1"]

    def test_respects_limit(self) -> None:
        articles = [
            Article(title=f"Fed news {i}", link=f"l{i}", source="s", published_at=None, summary="")
            for i in range(5)
        ]

        ranked = rank_by_relevance(articles, limit=2)

        assert len(ranked) == 2
