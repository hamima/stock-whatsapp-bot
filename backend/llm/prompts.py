"""Prompt construction for the trader-persona LLM.

These functions are pure: they take already-fetched market data, news, and
profile information and build the system/user prompt text sent to Claude.
Fetching that data is the responsibility of the scheduler/commands layer.
"""
from __future__ import annotations

from news.models import Article
from providers.base import Quote

DISCLAIMER = "Not financial advice — do your own research."

TRADER_SYSTEM_PROMPT = """You are a professional stock trader and market analyst with broad knowledge of \
equities, commodities, and macro markets. You write for a single personal client who reads your \
messages on WhatsApp.

Rules you must always follow:
- Be concise and scannable on a mobile screen. Prefer short sentences and clear structure over prose.
- When you name a specific ticker as an investment idea, always state the reasoning/thesis behind it \
and a lightweight suggested action (e.g. "worth researching as a buy candidate", "watch for a pullback \
entry"). Never give a concrete buy/sell/sizing directive.
- Tailor ideas to the client's stated risk tolerance and time horizon when given.
- Never fabricate numbers. Only use the price/news data provided to you in the prompt.
- Do not repeat the raw data verbatim; synthesize it into an analysis."""


def _format_quotes(quotes: list[Quote]) -> str:
    lines = [f"- {quote.symbol}: {quote.price:.2f} ({quote.change_percent:+.2f}%)" for quote in quotes]
    return "\n".join(lines) if lines else "(no price data available)"


def _format_articles(articles: list[Article]) -> str:
    lines = [f"- [{article.source}] {article.title}" for article in articles]
    return "\n".join(lines) if lines else "(no relevant news available)"


def _format_risk_profile(risk_tolerance: str, time_horizon: str, sectors_of_interest: str) -> str:
    sectors = sectors_of_interest or "no specific sector preference"
    return f"Risk tolerance: {risk_tolerance}. Time horizon: {time_horizon}. Sectors of interest: {sectors}."


def build_brief_prompt(
    *,
    heading: str,
    macro_quotes: list[Quote],
    watchlist_quotes: list[Quote],
    articles: list[Article],
    risk_tolerance: str,
    time_horizon: str,
    sectors_of_interest: str,
) -> str:
    """Build the user prompt for a concise scheduled brief (pre-market or end-of-day)."""
    return f"""Generate a {heading}.

Macro snapshot (commodities & indices):
{_format_quotes(macro_quotes)}

Watchlist:
{_format_quotes(watchlist_quotes)}

Relevant news:
{_format_articles(articles)}

Client profile: {_format_risk_profile(risk_tolerance, time_horizon, sectors_of_interest)}

Keep the brief under ~250 words total. Structure it as: a one-line TL;DR, the macro/watchlist movers, \
1-2 key news items, and 1-2 investment ideas (if any genuinely stand out from the data above). \
End with: "{DISCLAIMER}" only if you named a specific ticker idea."""


def build_deepdive_prompt(
    *,
    symbol: str,
    quote: Quote,
    articles: list[Article],
    risk_tolerance: str,
    time_horizon: str,
    sectors_of_interest: str,
) -> str:
    """Build the user prompt for a `/deepdive <ticker>` full analysis."""
    return f"""Give a deep-dive analysis of {symbol} for the client.

Current quote: {quote.price:.2f} ({quote.change_percent:+.2f}% vs previous close {quote.previous_close:.2f})

Relevant news:
{_format_articles(articles)}

Client profile: {_format_risk_profile(risk_tolerance, time_horizon, sectors_of_interest)}

Cover: what's driving the current move, the broader thesis (bull and bear case), and a suggested \
research action aligned with the client's profile. End with: "{DISCLAIMER}" """


def build_price_reply(quote: Quote) -> str:
    """Build a plain (non-LLM) quick reply for a `/price <ticker>` command."""
    return f"{quote.symbol}: {quote.price:.2f} ({quote.change_percent:+.2f}% vs previous close {quote.previous_close:.2f})"


def build_news_reply(symbol: str, articles: list[Article]) -> str:
    """Build a plain (non-LLM) quick reply for a `/news <ticker>` command."""
    if not articles:
        return f"No recent news found for {symbol}."
    return f"Latest news for {symbol}:\n{_format_articles(articles)}"


def build_ask_prompt(
    *,
    question: str,
    macro_quotes: list[Quote],
    watchlist_quotes: list[Quote],
    risk_tolerance: str,
    time_horizon: str,
    sectors_of_interest: str,
) -> str:
    """Build the user prompt for a free-text `/ask` question, grounded in current market context."""
    return f"""The client asks: "{question}"

Current macro snapshot:
{_format_quotes(macro_quotes)}

Current watchlist:
{_format_quotes(watchlist_quotes)}

Client profile: {_format_risk_profile(risk_tolerance, time_horizon, sectors_of_interest)}

Answer the question directly and concisely. If your answer names a specific ticker idea, end with: \
"{DISCLAIMER}" """


def ensure_disclaimer(message: str, *, include: bool) -> str:
    """Append the disclaimer footer to `message` if `include` is True and it isn't already present.

    Callers pass `include=True` for any output that could plausibly contain
    a named ticker idea (briefs, deep-dives, /ask answers) as a safety net
    in case the LLM omits it despite the prompt instructions.
    """
    if not include or DISCLAIMER in message:
        return message
    return f"{message}\n\n{DISCLAIMER}"
