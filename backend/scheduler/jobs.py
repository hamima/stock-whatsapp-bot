"""APScheduler job definitions and registration for scheduled briefs and intraday alerts."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from commands.context import CommandContext
from commands.handlers import generate_brief
from db.repositories import AlertStateRepository, WatchlistRepository
from db.session import get_session
from providers.base import MarketDataUnavailableError
from providers.symbols import DEFAULT_MACRO_SYMBOLS
from whatsapp.client import OutboundMessenger

logger = logging.getLogger(__name__)

DEFAULT_ALERT_THRESHOLD_PERCENT = 3.0


def _run_brief_job(context: CommandContext, whatsapp_client: OutboundMessenger, recipient: str, heading: str) -> None:
    """Generate and send a scheduled brief, notifying the user over WhatsApp even on failure."""
    try:
        message = generate_brief(context, heading=heading)
    except Exception:
        logger.exception("Failed to generate scheduled brief: %s", heading)
        message = f"\u26a0\ufe0f Couldn't generate today's {heading} due to an internal error. Check the logs."

    try:
        whatsapp_client.send_text_message(to=recipient, body=message)
    except Exception:
        logger.exception("Failed to send scheduled brief over WhatsApp: %s", heading)


def _run_alert_check(
    context: CommandContext,
    whatsapp_client: OutboundMessenger,
    recipient: str,
    threshold_percent: float = DEFAULT_ALERT_THRESHOLD_PERCENT,
) -> None:
    """Check the default macro symbols and watchlist for a sharp move, alerting with per-symbol cooldown."""
    try:
        with get_session() as session:
            watchlist_symbols = [item.symbol for item in WatchlistRepository(session).list_all()]
    except Exception:
        logger.exception("Failed to load watchlist for intraday alert check")
        watchlist_symbols = []

    symbols_to_check = [macro.canonical for macro in DEFAULT_MACRO_SYMBOLS] + watchlist_symbols

    for symbol in symbols_to_check:
        try:
            quote = context.market_data.get_quote(symbol)
        except MarketDataUnavailableError:
            continue
        except Exception:
            logger.exception("Unexpected error fetching quote for intraday alert check: %s", symbol)
            continue

        if abs(quote.change_percent) < threshold_percent:
            continue

        try:
            with get_session() as session:
                alert_repo = AlertStateRepository(session)
                if alert_repo.is_in_cooldown(symbol):
                    continue
                alert_repo.record_alert(symbol, quote.change_percent)
        except Exception:
            logger.exception("Failed to check/update alert cooldown state for %s", symbol)
            continue

        message = (
            f"\U0001f6a8 {symbol} moved {quote.change_percent:+.2f}% "
            f"(now {quote.price:.2f}, previous close {quote.previous_close:.2f})"
        )
        try:
            whatsapp_client.send_text_message(to=recipient, body=message)
        except Exception:
            logger.exception("Failed to send intraday alert over WhatsApp for %s", symbol)


def build_scheduler(
    context: CommandContext,
    whatsapp_client: OutboundMessenger,
    recipient: str,
    timezone: str,
) -> BackgroundScheduler:
    """Build (but do not yet start) the application's APScheduler instance with all jobs registered.

    Jobs:
    - Pre-market brief: 07:30, weekdays.
    - End-of-day wrap-up: 22:30, weekdays.
    - Intraday alert check: every 15 minutes, roughly during US market hours
      (15:00-22:00 local time, weekdays) - a slightly wider window than the
      exact 15:30-22:00 target for simplicity, which is harmless since it
      only means a few extra checks right before/after the close.
    """
    scheduler = BackgroundScheduler(timezone=timezone)

    scheduler.add_job(
        _run_brief_job,
        trigger=CronTrigger(day_of_week="mon-fri", hour=7, minute=30, timezone=timezone),
        args=[context, whatsapp_client, recipient, "pre-market brief"],
        id="pre_market_brief",
        replace_existing=True,
    )
    scheduler.add_job(
        _run_brief_job,
        trigger=CronTrigger(day_of_week="mon-fri", hour=22, minute=30, timezone=timezone),
        args=[context, whatsapp_client, recipient, "end-of-day wrap-up"],
        id="end_of_day_brief",
        replace_existing=True,
    )
    scheduler.add_job(
        _run_alert_check,
        trigger=CronTrigger(day_of_week="mon-fri", hour="15-22", minute="*/15", timezone=timezone),
        args=[context, whatsapp_client, recipient],
        id="intraday_alert_check",
        replace_existing=True,
    )

    return scheduler
