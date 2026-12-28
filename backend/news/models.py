"""Data types for ingested news articles."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Article:
    """A single news article pulled from an RSS feed."""

    title: str
    link: str
    source: str
    published_at: datetime | None
    summary: str
