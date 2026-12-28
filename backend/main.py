"""FastAPI application entrypoint for the personal WhatsApp stock trading assistant."""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from commands.context import CommandContext
from commands.router import CommandRouter
from config.settings import get_settings
from db.session import init_db
from llm.claude_client import ClaudeClient
from news.rss_fetcher import RssFetcher
from providers import build_default_provider
from scheduler import build_scheduler
from whatsapp.client import OutboundMessenger, WhatsAppClient
from whatsapp.console_client import ConsoleWhatsAppClient
from whatsapp.webhook import create_webhook_router

logging.basicConfig(level=get_settings().log_level)
# httpx/httpcore log full request URLs at INFO level, which would leak API
# keys passed as query parameters (e.g. Finnhub's `token=...`) into logs -
# keep them at WARNING so only real problems are logged.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

_settings = get_settings()
_whatsapp_client: OutboundMessenger = ConsoleWhatsAppClient() if _settings.whatsapp_dry_run else WhatsAppClient()
_command_context = CommandContext(
    market_data=build_default_provider(),
    news_fetcher=RssFetcher(),
    llm_client=ClaudeClient(),
)
_scheduler = build_scheduler(
    context=_command_context,
    whatsapp_client=_whatsapp_client,
    recipient=_settings.allowed_phone_number,
    timezone=_settings.timezone,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize the database schema and start the background scheduler on startup."""
    logger.info("Initializing database schema")
    init_db()
    logger.info("Starting background scheduler")
    _scheduler.start()
    yield
    logger.info("Shutting down background scheduler")
    _scheduler.shutdown(wait=False)


app = FastAPI(title="Personal WhatsApp Stock Trading Assistant", lifespan=lifespan)
app.include_router(
    create_webhook_router(message_handler=CommandRouter(_command_context), whatsapp_client=_whatsapp_client)
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Basic liveness check used for container/VM health monitoring."""
    return {"status": "ok"}
