"""A WhatsApp client stand-in for local development: logs messages instead of sending them.

Enabled via the `WHATSAPP_DRY_RUN` setting, so the rest of the application
(webhook handling, command routing, scheduled jobs) can be exercised locally
without needing real, working WhatsApp Cloud API credentials.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class ConsoleWhatsAppClient:
    """Implements `OutboundMessenger` by logging/printing instead of calling the WhatsApp Cloud API."""

    def send_text_message(self, to: str, body: str) -> None:
        """Log the message that would have been sent, instead of sending it."""
        logger.info("[DRY RUN] Would send WhatsApp message to %s:\n%s", to, body)
        print(f"\n--- [DRY RUN] WhatsApp reply to {to} ---\n{body}\n--- end ---\n")
