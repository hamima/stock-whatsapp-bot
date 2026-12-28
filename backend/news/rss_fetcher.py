"""Fetches and parses RSS feeds, deduplicating already-seen articles."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from time import mktime
from typing import Any

import feedparser

from news.feeds import DEFAULT_RSS_FEEDS
from news.models import Article

logger = logging.getLogger(__name__)


class RssFetcher:
    """Polls a configured list of RSS feeds and returns new articles.

    Tracks previously seen article links in memory to avoid returning
    duplicates across repeated calls within the same process lifetime.
    """

    def __init__(self, feeds: tuple[tuple[str, str], ...] = DEFAULT_RSS_FEEDS) -> None:
        self._feeds = feeds
        self._seen_links: set[str] = set()

    def fetch_new_articles(self) -> list[Article]:
        """Fetch all configured feeds and return articles not yet seen, newest first."""
        articles: list[Article] = []
        for source_name, feed_url in self._feeds:
            articles.extend(self._fetch_feed(source_name, feed_url))

        articles.sort(
            key=lambda article: article.published_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return articles

    def _fetch_feed(self, source_name: str, feed_url: str) -> list[Article]:
        try:
            parsed = feedparser.parse(feed_url)
        except Exception as exc:  # feedparser swallows most errors internally, but guard anyway
            logger.warning("Failed to fetch RSS feed '%s' (%s): %s", source_name, feed_url, exc)
            return []

        entries = parsed.get("entries", [])
        if parsed.get("bozo") and not entries:
            logger.warning(
                "RSS feed '%s' (%s) returned no usable entries: %s",
                source_name,
                feed_url,
                parsed.get("bozo_exception"),
            )
            return []

        new_articles: list[Article] = []
        for entry in entries:
            link = entry.get("link")
            if not link or link in self._seen_links:
                continue
            self._seen_links.add(link)
            new_articles.append(
                Article(
                    title=entry.get("title", "").strip(),
                    link=link,
                    source=source_name,
                    published_at=self._parse_published(entry),
                    summary=entry.get("summary", "").strip(),
                )
            )
        return new_articles

    @staticmethod
    def _parse_published(entry: Any) -> datetime | None:
        """Extract a timezone-aware published datetime from a feedparser entry, if available."""
        time_struct = entry.get("published_parsed") or entry.get("updated_parsed")
        if time_struct is None:
            return None
        return datetime.fromtimestamp(mktime(time_struct), tz=timezone.utc)
