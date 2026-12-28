"""Unit tests for the on-demand command router and handlers.

All external dependencies (market data, news, LLM, and the database) are
faked or redirected to an in-memory SQLite database, so no network calls or
real environment variables are needed.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import commands.handlers as handlers_module
from commands.context import CommandContext
from commands.router import CommandRouter
from db.models import Base
from news.models import Article
from providers.base import MarketDataUnavailableError, Quote


@pytest.fixture(autouse=True)
def in_memory_db(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Redirect every `get_session()` call made by command handlers to a fresh in-memory SQLite DB."""
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine, future=True)

    @contextmanager
    def fake_get_session() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    monkeypatch.setattr(handlers_module, "get_session", fake_get_session)
    yield
    engine.dispose()


class _FakeMarketData:
    def __init__(self, quotes: dict[str, Quote] | None = None) -> None:
        self._quotes = quotes or {}

    def get_quote(self, symbol: str) -> Quote:
        quote = self._quotes.get(symbol.upper())
        if quote is None:
            raise MarketDataUnavailableError(f"no quote for {symbol}")
        return quote


class _FakeNewsFetcher:
    def __init__(self, articles: list[Article] | None = None) -> None:
        self._articles = articles or []

    def fetch_new_articles(self) -> list[Article]:
        return self._articles


class _FakeLlmClient:
    def __init__(self, reply: str = "Mocked LLM reply.") -> None:
        self.reply = reply
        self.last_system_prompt: str | None = None
        self.last_user_prompt: str | None = None
        self.last_history: list[dict[str, str]] | None = None

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1024) -> str:
        self.last_system_prompt = system_prompt
        self.last_user_prompt = user_prompt
        return self.reply

    def complete_with_history(
        self, system_prompt: str, messages: list[dict[str, str]], max_tokens: int = 1024
    ) -> str:
        self.last_system_prompt = system_prompt
        self.last_history = messages
        return self.reply


def _make_quote(symbol: str, change_percent: float = 1.0) -> Quote:
    return Quote(
        symbol=symbol,
        price=100.0,
        previous_close=99.0,
        change_percent=change_percent,
        as_of=datetime.now(timezone.utc),
        source="test",
    )


def _build_router(
    market_data: _FakeMarketData | None = None,
    news_fetcher: _FakeNewsFetcher | None = None,
    llm_client: _FakeLlmClient | None = None,
) -> CommandRouter:
    context = CommandContext(
        market_data=market_data or _FakeMarketData(),
        news_fetcher=news_fetcher or _FakeNewsFetcher(),
        llm_client=llm_client or _FakeLlmClient(),
    )
    return CommandRouter(context)


class TestCommandRouterDispatch:
    def test_unrecognized_command_falls_back_to_ask(self) -> None:
        llm_client = _FakeLlmClient(reply="Some answer.")
        router = _build_router(llm_client=llm_client)

        reply = router.handle("/unknowncommand something")

        assert "Some answer." in reply

    def test_plain_text_falls_back_to_ask(self) -> None:
        llm_client = _FakeLlmClient(reply="Some answer.")
        router = _build_router(llm_client=llm_client)

        reply = router.handle("What's moving gold today?")

        assert "Some answer." in reply

    def test_empty_text_returns_help(self) -> None:
        router = _build_router()

        reply = router.handle("   ")

        assert "Available commands" in reply

    def test_handler_exception_is_caught_and_reported(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _boom(context: CommandContext, args: str) -> str:
            raise RuntimeError("boom")

        router = _build_router()
        monkeypatch.setitem(router._handlers, "/price", _boom)

        reply = router.handle("/price AAPL")

        assert "went wrong" in reply


class TestWatchlistCommands:
    def test_watch_then_watchlist(self) -> None:
        router = _build_router()

        router.handle("/watch aapl")
        reply = router.handle("/watchlist")

        assert "AAPL" in reply

    def test_unwatch_removes_symbol(self) -> None:
        router = _build_router()
        router.handle("/watch AAPL")

        reply = router.handle("/unwatch AAPL")

        assert "Removed AAPL" in reply
        assert "AAPL" not in router.handle("/watchlist")

    def test_watch_without_ticker_shows_usage(self) -> None:
        router = _build_router()

        reply = router.handle("/watch")

        assert "Usage" in reply


class TestProfileCommand:
    def test_profile_shows_defaults(self) -> None:
        router = _build_router()

        reply = router.handle("/profile")

        assert "moderate" in reply

    def test_profile_update(self) -> None:
        router = _build_router()

        reply = router.handle("/profile risk=aggressive horizon=long-term sectors=tech,healthcare")

        assert "aggressive" in reply
        assert "long-term" in reply


class TestPriceCommand:
    def test_price_returns_quote(self) -> None:
        router = _build_router(market_data=_FakeMarketData({"AAPL": _make_quote("AAPL")}))

        reply = router.handle("/price AAPL")

        assert "AAPL" in reply
        assert "100.00" in reply

    def test_price_handles_unavailable_symbol(self) -> None:
        router = _build_router()

        reply = router.handle("/price UNKNOWN")

        assert "Couldn't fetch" in reply


class TestNewsCommand:
    def test_news_lists_relevant_articles(self) -> None:
        articles = [Article(title="AAPL unveils new product", link="l1", source="s", published_at=None, summary="")]
        router = _build_router(news_fetcher=_FakeNewsFetcher(articles))

        reply = router.handle("/news AAPL")

        assert "AAPL unveils new product" in reply

    def test_news_handles_no_articles(self) -> None:
        router = _build_router()

        reply = router.handle("/news AAPL")

        assert "No recent news" in reply


class TestDeepdiveCommand:
    def test_deepdive_returns_llm_reply_with_disclaimer(self) -> None:
        llm_client = _FakeLlmClient(reply="Here is the analysis.")
        router = _build_router(market_data=_FakeMarketData({"AAPL": _make_quote("AAPL")}), llm_client=llm_client)

        reply = router.handle("/deepdive AAPL")

        assert "Here is the analysis." in reply
        assert "Not financial advice" in reply


class TestBriefCommand:
    def test_brief_returns_llm_reply(self) -> None:
        llm_client = _FakeLlmClient(reply="Markets are mixed today.")
        router = _build_router(llm_client=llm_client)

        reply = router.handle("/brief")

        assert "Markets are mixed today." in reply


class TestAskCommand:
    def test_ask_requires_a_question(self) -> None:
        router = _build_router()

        reply = router.handle("/ask")

        assert "Usage" in reply

    def test_ask_returns_llm_reply_and_persists_history(self) -> None:
        llm_client = _FakeLlmClient(reply="42.")
        router = _build_router(llm_client=llm_client)

        first_reply = router.handle("/ask what is the answer to everything")
        second_reply = router.handle("/ask and again")

        assert "42." in first_reply
        assert "42." in second_reply
        assert llm_client.last_history is not None
        assert len(llm_client.last_history) == 3
