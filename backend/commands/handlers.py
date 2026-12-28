"""Command handler implementations.

Each handler has the signature `(context: CommandContext, args: str) -> str`,
where `args` is the raw text following the command (already stripped), and
returns the reply text to send back over WhatsApp. Handlers keep database
sessions short-lived and never hold one open across a network/LLM call.
"""
from __future__ import annotations

from commands.context import CommandContext
from db.repositories import ConversationRepository, RiskProfileRepository, WatchlistRepository
from db.session import get_session
from llm.prompts import (
    TRADER_SYSTEM_PROMPT,
    build_ask_prompt,
    build_brief_prompt,
    build_deepdive_prompt,
    build_news_reply,
    build_price_reply,
    ensure_disclaimer,
)
from news.relevance import rank_by_relevance
from providers.base import MarketDataUnavailableError, Quote
from providers.symbols import DEFAULT_MACRO_SYMBOLS

HELP_TEXT = """Available commands:
/brief - regenerate today's market brief now
/price <ticker> - quick quote for a symbol
/news <ticker> - latest headlines for a symbol
/deepdive <ticker> - full analysis of a symbol
/ask <question> - ask anything, grounded in current market data
/watch <ticker> - add a symbol to your watchlist
/unwatch <ticker> - remove a symbol from your watchlist
/watchlist - show your current watchlist
/profile - view or update your risk profile (e.g. /profile risk=aggressive horizon=long-term sectors=tech)
/help - show this message"""


def _safe_quote(context: CommandContext, symbol: str) -> Quote | None:
    """Fetch a quote, returning None instead of raising if no provider can serve it."""
    try:
        return context.market_data.get_quote(symbol)
    except MarketDataUnavailableError:
        return None


def _macro_quotes(context: CommandContext) -> list[Quote]:
    quotes = []
    for macro in DEFAULT_MACRO_SYMBOLS:
        quote = _safe_quote(context, macro.canonical)
        if quote is not None:
            quotes.append(quote)
    return quotes


def _watchlist_quotes(context: CommandContext, symbols: list[str]) -> list[Quote]:
    quotes = []
    for symbol in symbols:
        quote = _safe_quote(context, symbol)
        if quote is not None:
            quotes.append(quote)
    return quotes


def handle_help(context: CommandContext, args: str) -> str:
    return HELP_TEXT


def handle_watch(context: CommandContext, args: str) -> str:
    symbol = args.strip().upper()
    if not symbol:
        return "Usage: /watch <ticker>"
    with get_session() as session:
        WatchlistRepository(session).add(symbol)
    return f"Added {symbol} to your watchlist."


def handle_unwatch(context: CommandContext, args: str) -> str:
    symbol = args.strip().upper()
    if not symbol:
        return "Usage: /unwatch <ticker>"
    with get_session() as session:
        removed = WatchlistRepository(session).remove(symbol)
    return f"Removed {symbol} from your watchlist." if removed else f"{symbol} wasn't on your watchlist."


def handle_watchlist(context: CommandContext, args: str) -> str:
    with get_session() as session:
        symbols = [item.symbol for item in WatchlistRepository(session).list_all()]
    if not symbols:
        return "Your watchlist is empty. Add a symbol with /watch <ticker>."
    return "Your watchlist:\n" + "\n".join(f"- {symbol}" for symbol in symbols)


def handle_profile(context: CommandContext, args: str) -> str:
    with get_session() as session:
        repo = RiskProfileRepository(session)
        if not args.strip():
            profile = repo.get_or_create()
            return (
                f"Risk tolerance: {profile.risk_tolerance}\n"
                f"Time horizon: {profile.time_horizon}\n"
                f"Sectors of interest: {profile.sectors_of_interest or '(none set)'}"
            )

        updates: dict[str, str] = {}
        for token in args.split():
            if "=" not in token:
                continue
            key, _, value = token.partition("=")
            if key == "risk":
                updates["risk_tolerance"] = value
            elif key == "horizon":
                updates["time_horizon"] = value
            elif key == "sectors":
                updates["sectors_of_interest"] = value.replace(",", ", ")

        if not updates:
            return "Usage: /profile risk=<tolerance> horizon=<horizon> sectors=<comma,separated>"

        profile = repo.update(**updates)
        return (
            f"Profile updated. Risk tolerance: {profile.risk_tolerance}, "
            f"time horizon: {profile.time_horizon}, sectors: {profile.sectors_of_interest or '(none set)'}"
        )


def handle_price(context: CommandContext, args: str) -> str:
    symbol = args.strip().upper()
    if not symbol:
        return "Usage: /price <ticker>"
    quote = _safe_quote(context, symbol)
    if quote is None:
        return f"Couldn't fetch a price for {symbol} right now."
    return build_price_reply(quote)


def handle_news(context: CommandContext, args: str) -> str:
    symbol = args.strip().upper()
    if not symbol:
        return "Usage: /news <ticker>"
    articles = rank_by_relevance(context.news_fetcher.fetch_new_articles(), watchlist_symbols=[symbol])
    return build_news_reply(symbol, articles)


def handle_deepdive(context: CommandContext, args: str) -> str:
    symbol = args.strip().upper()
    if not symbol:
        return "Usage: /deepdive <ticker>"
    quote = _safe_quote(context, symbol)
    if quote is None:
        return f"Couldn't fetch a price for {symbol} right now."

    articles = rank_by_relevance(context.news_fetcher.fetch_new_articles(), watchlist_symbols=[symbol])

    with get_session() as session:
        profile = RiskProfileRepository(session).get_or_create()
        risk_tolerance, time_horizon, sectors_of_interest = (
            profile.risk_tolerance,
            profile.time_horizon,
            profile.sectors_of_interest,
        )

    prompt = build_deepdive_prompt(
        symbol=symbol,
        quote=quote,
        articles=articles,
        risk_tolerance=risk_tolerance,
        time_horizon=time_horizon,
        sectors_of_interest=sectors_of_interest,
    )
    reply = context.llm_client.complete(TRADER_SYSTEM_PROMPT, prompt)
    return ensure_disclaimer(reply, include=True)


def generate_brief(context: CommandContext, heading: str) -> str:
    """Generate a full market brief for the given heading (e.g. "pre-market brief").

    Shared by the `/brief` command handler and the scheduled brief jobs.
    """
    with get_session() as session:
        watchlist_symbols = [item.symbol for item in WatchlistRepository(session).list_all()]
        profile = RiskProfileRepository(session).get_or_create()
        risk_tolerance, time_horizon, sectors_of_interest = (
            profile.risk_tolerance,
            profile.time_horizon,
            profile.sectors_of_interest,
        )

    macro_quotes = _macro_quotes(context)
    watchlist_quotes = _watchlist_quotes(context, watchlist_symbols)
    articles = rank_by_relevance(context.news_fetcher.fetch_new_articles(), watchlist_symbols=watchlist_symbols)

    prompt = build_brief_prompt(
        heading=heading,
        macro_quotes=macro_quotes,
        watchlist_quotes=watchlist_quotes,
        articles=articles,
        risk_tolerance=risk_tolerance,
        time_horizon=time_horizon,
        sectors_of_interest=sectors_of_interest,
    )
    reply = context.llm_client.complete(TRADER_SYSTEM_PROMPT, prompt)
    return ensure_disclaimer(reply, include=True)


def handle_brief(context: CommandContext, args: str) -> str:
    return generate_brief(context, heading="market brief")


def handle_ask(context: CommandContext, args: str) -> str:
    question = args.strip()
    if not question:
        return "Usage: /ask <question>"

    with get_session() as session:
        history = [
            {"role": message.role, "content": message.content}
            for message in ConversationRepository(session).recent_messages()
        ]
        profile = RiskProfileRepository(session).get_or_create()
        risk_tolerance, time_horizon, sectors_of_interest = (
            profile.risk_tolerance,
            profile.time_horizon,
            profile.sectors_of_interest,
        )
        watchlist_symbols = [item.symbol for item in WatchlistRepository(session).list_all()]

    macro_quotes = _macro_quotes(context)
    watchlist_quotes = _watchlist_quotes(context, watchlist_symbols)

    prompt = build_ask_prompt(
        question=question,
        macro_quotes=macro_quotes,
        watchlist_quotes=watchlist_quotes,
        risk_tolerance=risk_tolerance,
        time_horizon=time_horizon,
        sectors_of_interest=sectors_of_interest,
    )

    messages = history + [{"role": "user", "content": prompt}]
    reply = context.llm_client.complete_with_history(TRADER_SYSTEM_PROMPT, messages)
    reply = ensure_disclaimer(reply, include=True)

    with get_session() as session:
        conversation_repo = ConversationRepository(session)
        conversation_repo.add_message("user", question)
        conversation_repo.add_message("assistant", reply)

    return reply
