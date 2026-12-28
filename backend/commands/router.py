"""Command parsing and routing for inbound WhatsApp messages."""
from __future__ import annotations

import logging
from collections.abc import Callable

from commands import handlers
from commands.context import CommandContext
from whatsapp.models import InboundMessage

logger = logging.getLogger(__name__)

CommandHandler = Callable[[CommandContext, str], str]


class CommandRouter:
    """Parses inbound message text and dispatches it to the matching command handler.

    An instance is itself callable as `(InboundMessage) -> str`, so it
    satisfies `whatsapp.webhook.MessageHandler` and can be passed directly as
    `create_webhook_router(message_handler=router)`.
    """

    def __init__(self, context: CommandContext) -> None:
        self._context = context
        self._handlers: dict[str, CommandHandler] = {
            "/brief": handlers.handle_brief,
            "/price": handlers.handle_price,
            "/news": handlers.handle_news,
            "/deepdive": handlers.handle_deepdive,
            "/ask": handlers.handle_ask,
            "/help": handlers.handle_help,
            "/watch": handlers.handle_watch,
            "/unwatch": handlers.handle_unwatch,
            "/watchlist": handlers.handle_watchlist,
            "/profile": handlers.handle_profile,
        }

    def __call__(self, message: InboundMessage) -> str:
        return self.handle(message.text)

    def handle(self, text: str) -> str:
        """Route raw message text to the matching command handler.

        Text not starting with a recognized command is treated as a
        free-text question and routed to `/ask`.
        """
        stripped = text.strip()
        if not stripped:
            return handlers.handle_help(self._context, "")

        if not stripped.startswith("/"):
            return handlers.handle_ask(self._context, stripped)

        command, _, rest = stripped.partition(" ")
        handler = self._handlers.get(command.lower())
        if handler is None:
            return handlers.handle_ask(self._context, stripped)

        try:
            return handler(self._context, rest.strip())
        except Exception:
            logger.exception("Command handler failed for '%s'", command)
            return "Sorry, something went wrong handling that command. Please try again."
