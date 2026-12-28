"""Default RSS feed sources for daily financial news ingestion.

RSS feed URLs change over time without notice; verify these periodically
and update as needed.
"""
from __future__ import annotations

DEFAULT_RSS_FEEDS: tuple[tuple[str, str], ...] = (
    ("Reuters Business", "https://feeds.reuters.com/reuters/businessNews"),
    ("Bloomberg Markets", "https://feeds.bloomberg.com/markets/news.rss"),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("Investing.com", "https://www.investing.com/rss/news.rss"),
    ("Yahoo Finance News", "https://finance.yahoo.com/news/rssindex"),
    ("Seeking Alpha", "https://seekingalpha.com/feed.xml"),
)
