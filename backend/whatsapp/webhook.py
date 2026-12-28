"""WhatsApp Cloud API webhook: verification handshake and inbound message handling."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response

from config.settings import get_settings
from whatsapp.access_control import is_allowed_sender
from whatsapp.client import OutboundMessenger, WhatsAppClient
from whatsapp.models import InboundMessage

logger = logging.getLogger(__name__)

MessageHandler = Callable[[InboundMessage], "str | None"]


def parse_inbound_messages(payload: dict[str, Any]) -> list[InboundMessage]:
    """Extract normalized text messages from a raw WhatsApp Cloud API webhook payload.

    Non-text messages (images, reactions, status updates, etc.) are ignored.
    """
    messages: list[InboundMessage] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for raw_message in value.get("messages", []):
                if raw_message.get("type") != "text":
                    continue
                text = raw_message.get("text", {}).get("body")
                sender = raw_message.get("from")
                message_id = raw_message.get("id", "")
                if not text or not sender:
                    continue
                messages.append(InboundMessage(sender=sender, text=text, message_id=message_id))
    return messages


def default_echo_handler(message: InboundMessage) -> str:
    """Fallback message handler used until the command router (a later workstream) is wired in."""
    return f"Got it: {message.text}"


def create_webhook_router(
    message_handler: MessageHandler = default_echo_handler,
    whatsapp_client: OutboundMessenger | None = None,
) -> APIRouter:
    """Build the webhook router, with the message handler and outbound client injectable for testing.

    The default handler is a simple echo, swapped out once command routing
    (a separate workstream) is implemented.
    """
    router = APIRouter()
    settings = get_settings()
    client: OutboundMessenger = whatsapp_client or WhatsAppClient()

    @router.get("/webhook")
    def verify_webhook(
        hub_mode: str = Query(alias="hub.mode"),
        hub_verify_token: str = Query(alias="hub.verify_token"),
        hub_challenge: str = Query(alias="hub.challenge"),
    ) -> Response:
        """Handle Meta's webhook verification handshake."""
        if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
            return Response(content=hub_challenge, media_type="text/plain")
        raise HTTPException(status_code=403, detail="Webhook verification failed")

    @router.post("/webhook")
    async def receive_webhook(request: Request) -> dict[str, str]:
        """Receive inbound WhatsApp messages, enforce the sender allowlist, and dispatch them."""
        payload = await request.json()
        for message in parse_inbound_messages(payload):
            if not is_allowed_sender(message.sender, settings.allowed_phone_number):
                logger.info("Ignoring message from non-allowlisted sender %s", message.sender)
                continue
            logger.info("Received message from %s: %s", message.sender, message.text)
            reply = message_handler(message)
            if reply:
                client.send_text_message(to=message.sender, body=reply)
        return {"status": "received"}

    return router
