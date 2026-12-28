"""Unit tests for the Claude client wrapper and the trader-persona prompt builders.

The Anthropic SDK is replaced with an in-process fake in every ClaudeClient
test, so no live API calls are made.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from llm.claude_client import ClaudeClient
from llm.prompts import (
    DISCLAIMER,
    build_ask_prompt,
    build_brief_prompt,
    build_deepdive_prompt,
    build_news_reply,
    build_price_reply,
    ensure_disclaimer,
)
from news.models import Article
from providers.base import Quote


@dataclass
class _FakeContentBlock:
    type: str
    text: str


@dataclass
class _FakeResponse:
    content: list[_FakeContentBlock]


class _FakeMessages:
    def __init__(self, response_text: str) -> None:
        self._response_text = response_text
        self.last_call_kwargs: dict[str, Any] | None = None

    def create(self, **kwargs: Any) -> _FakeResponse:
        self.last_call_kwargs = kwargs
        return _FakeResponse(content=[_FakeContentBlock(type="text", text=self._response_text)])


class _FakeAnthropicClient:
    def __init__(self, response_text: str) -> None:
        self.messages = _FakeMessages(response_text)


class TestClaudeClient:
    def test_complete_returns_text_from_response(self) -> None:
        fake_client = _FakeAnthropicClient("Markets are up today.")
        client = ClaudeClient(model="test-model", client=fake_client)

        reply = client.complete("system prompt", "user prompt")

        assert reply == "Markets are up today."

    def test_complete_passes_model_and_system_prompt(self) -> None:
        fake_client = _FakeAnthropicClient("ok")
        client = ClaudeClient(model="test-model", client=fake_client)

        client.complete("You are a trader.", "What's up?")

        assert fake_client.messages.last_call_kwargs["model"] == "test-model"
        assert fake_client.messages.last_call_kwargs["system"] == "You are a trader."

    def test_complete_with_history_sends_full_message_list(self) -> None:
        fake_client = _FakeAnthropicClient("ok")
        client = ClaudeClient(model="test-model", client=fake_client)
        history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]

        client.complete_with_history("system", history)

        assert fake_client.messages.last_call_kwargs["messages"] == history


def _make_quote(symbol: str) -> Quote:
    return Quote(
        symbol=symbol,
        price=100.0,
        previous_close=95.0,
        change_percent=5.26,
        as_of=datetime.now(timezone.utc),
        source="test",
    )


def _make_article(title: str) -> Article:
    return Article(title=title, link="https://example.com", source="Test Source", published_at=None, summary="")


class TestPromptBuilders:
    def test_build_brief_prompt_includes_all_sections(self) -> None:
        prompt = build_brief_prompt(
            heading="pre-market brief",
            macro_quotes=[_make_quote("GOLD")],
            watchlist_quotes=[_make_quote("AAPL")],
            articles=[_make_article("Fed signals rate cut")],
            risk_tolerance="moderate",
            time_horizon="swing",
            sectors_of_interest="tech",
        )

        assert "GOLD" in prompt
        assert "AAPL" in prompt
        assert "Fed signals rate cut" in prompt
        assert "moderate" in prompt
        assert DISCLAIMER in prompt

    def test_build_deepdive_prompt_includes_quote_and_news(self) -> None:
        prompt = build_deepdive_prompt(
            symbol="AAPL",
            quote=_make_quote("AAPL"),
            articles=[_make_article("AAPL unveils new phone")],
            risk_tolerance="aggressive",
            time_horizon="long-term",
            sectors_of_interest="",
        )

        assert "AAPL" in prompt
        assert "AAPL unveils new phone" in prompt
        assert "aggressive" in prompt

    def test_build_price_reply_formats_quote(self) -> None:
        reply = build_price_reply(_make_quote("AAPL"))

        assert reply == "AAPL: 100.00 (+5.26% vs previous close 95.00)"

    def test_build_news_reply_handles_empty_articles(self) -> None:
        reply = build_news_reply("AAPL", [])

        assert reply == "No recent news found for AAPL."

    def test_build_news_reply_lists_articles(self) -> None:
        reply = build_news_reply("AAPL", [_make_article("AAPL beats estimates")])

        assert "AAPL beats estimates" in reply

    def test_build_ask_prompt_includes_question_and_context(self) -> None:
        prompt = build_ask_prompt(
            question="What's moving gold today?",
            macro_quotes=[_make_quote("GOLD")],
            watchlist_quotes=[],
            risk_tolerance="moderate",
            time_horizon="swing",
            sectors_of_interest="",
        )

        assert "What's moving gold today?" in prompt
        assert "GOLD" in prompt


class TestEnsureDisclaimer:
    def test_appends_disclaimer_when_requested_and_missing(self) -> None:
        result = ensure_disclaimer("Some idea about AAPL.", include=True)

        assert result.endswith(DISCLAIMER)

    def test_does_not_duplicate_existing_disclaimer(self) -> None:
        message = f"Some idea about AAPL.\n\n{DISCLAIMER}"

        result = ensure_disclaimer(message, include=True)

        assert result == message

    def test_does_not_append_when_not_requested(self) -> None:
        result = ensure_disclaimer("General market commentary.", include=False)

        assert DISCLAIMER not in result
