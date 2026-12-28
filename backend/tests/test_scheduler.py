"""Unit tests for the scheduled brief and intraday alert check job functions.

These tests call the job functions directly (bypassing APScheduler's actual
triggers) with faked dependencies, so no network calls, LLM calls, or real
scheduling occurs.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import commands.handlers as handlers_module
import scheduler.jobs as jobs_module
from commands.context import CommandContext
from db.models import Base
from news.models import Article
from providers.base import MarketDataUnavailableError, Quote
from scheduler.jobs import DEFAULT_ALERT_THRESHOLD_PERCENT, _run_alert_check, _run_brief_job, build_scheduler


@pytest.fixture(autouse=True)
def in_memory_db(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Redirect every `get_session()` call made by scheduler jobs to a fresh in-memory SQLite DB."""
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

    monkeypatch.setattr(jobs_module, "get_session", fake_get_session)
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
    def fetch_new_articles(self) -> list[Article]:
        return []


class _FakeLlmClient:
    def __init__(self, reply: str = "Brief content.", should_fail: bool = False) -> None:
        self.reply = reply
        self.should_fail = should_fail

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = 1024) -> str:
        if self.should_fail:
            raise RuntimeError("LLM request failed")
        return self.reply


class _FakeWhatsAppClient:
    def __init__(self) -> None:
        self.sent_messages: list[tuple[str, str]] = []

    def send_text_message(self, to: str, body: str) -> None:
        self.sent_messages.append((to, body))


def _make_quote(symbol: str, change_percent: float) -> Quote:
    return Quote(
        symbol=symbol,
        price=100.0,
        previous_close=100.0 / (1 + change_percent / 100),
        change_percent=change_percent,
        as_of=datetime.now(timezone.utc),
        source="test",
    )


def _make_context(
    market_data: _FakeMarketData | None = None, llm_client: _FakeLlmClient | None = None
) -> CommandContext:
    return CommandContext(
        market_data=market_data or _FakeMarketData(),
        news_fetcher=_FakeNewsFetcher(),
        llm_client=llm_client or _FakeLlmClient(),
    )


class TestRunBriefJob:
    def test_sends_generated_brief(self) -> None:
        context = _make_context(llm_client=_FakeLlmClient(reply="Markets look calm."))
        whatsapp = _FakeWhatsAppClient()

        _run_brief_job(context, whatsapp, "+31612345678", "pre-market brief")

        assert len(whatsapp.sent_messages) == 1
        to, body = whatsapp.sent_messages[0]
        assert to == "+31612345678"
        assert "Markets look calm." in body

    def test_sends_fallback_message_when_generation_fails(self) -> None:
        context = _make_context(llm_client=_FakeLlmClient(should_fail=True))
        whatsapp = _FakeWhatsAppClient()

        _run_brief_job(context, whatsapp, "+31612345678", "pre-market brief")

        assert len(whatsapp.sent_messages) == 1
        _, body = whatsapp.sent_messages[0]
        assert "Couldn't generate" in body

    def test_does_not_raise_when_sending_fails(self) -> None:
        context = _make_context()

        class _FailingWhatsAppClient:
            def send_text_message(self, to: str, body: str) -> None:
                raise RuntimeError("send failed")

        _run_brief_job(context, _FailingWhatsAppClient(), "+31612345678", "pre-market brief")


class TestRunAlertCheck:
    def test_sends_alert_when_threshold_exceeded(self) -> None:
        market_data = _FakeMarketData({"GOLD": _make_quote("GOLD", 4.0)})
        context = _make_context(market_data=market_data)
        whatsapp = _FakeWhatsAppClient()

        _run_alert_check(context, whatsapp, "+31612345678")

        matching = [msg for msg in whatsapp.sent_messages if "GOLD" in msg[1]]
        assert len(matching) == 1
        assert "+4.00%" in matching[0][1]

    def test_does_not_alert_below_threshold(self) -> None:
        market_data = _FakeMarketData({"GOLD": _make_quote("GOLD", 1.0)})
        context = _make_context(market_data=market_data)
        whatsapp = _FakeWhatsAppClient()

        _run_alert_check(context, whatsapp, "+31612345678")

        assert whatsapp.sent_messages == []

    def test_respects_cooldown_on_second_check(self) -> None:
        market_data = _FakeMarketData({"GOLD": _make_quote("GOLD", 4.0)})
        context = _make_context(market_data=market_data)
        whatsapp = _FakeWhatsAppClient()

        _run_alert_check(context, whatsapp, "+31612345678", threshold_percent=DEFAULT_ALERT_THRESHOLD_PERCENT)
        _run_alert_check(context, whatsapp, "+31612345678", threshold_percent=DEFAULT_ALERT_THRESHOLD_PERCENT)

        matching = [msg for msg in whatsapp.sent_messages if "GOLD" in msg[1]]
        assert len(matching) == 1

    def test_skips_symbols_with_no_quote(self) -> None:
        context = _make_context(market_data=_FakeMarketData())
        whatsapp = _FakeWhatsAppClient()

        _run_alert_check(context, whatsapp, "+31612345678")

        assert whatsapp.sent_messages == []


class TestBuildScheduler:
    def test_registers_expected_jobs(self) -> None:
        context = _make_context()
        whatsapp = _FakeWhatsAppClient()

        scheduler = build_scheduler(context, whatsapp, "+31612345678", "Europe/Amsterdam")

        job_ids = {job.id for job in scheduler.get_jobs()}
        assert job_ids == {"pre_market_brief", "end_of_day_brief", "intraday_alert_check"}
