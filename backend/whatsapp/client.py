"""Outbound WhatsApp Cloud API client."""
from __future__ import annotations

import logging
from typing import Protocol

import httpx

from config.settings import get_settings

logger = logging.getLogger(__name__)

_API_VERSION = "v19.0"
_MAX_RETRIES = 2


class OutboundMessenger(Protocol):
    """Interface for anything capable of sending an outbound WhatsApp text message."""

    def send_text_message(self, to: str, body: str) -> None: ...


class WhatsAppClient:
    """Sends outbound text messages via the Meta WhatsApp Cloud API."""

    def __init__(
        self,
        access_token: str | None = None,
        phone_number_id: str | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self._access_token = access_token if access_token is not None else get_settings().whatsapp_cloud_api_token
        self._phone_number_id = (
            phone_number_id if phone_number_id is not None else get_settings().whatsapp_phone_number_id
        )
        self._client = client or httpx.Client(base_url=f"https://graph.facebook.com/{_API_VERSION}", timeout=10.0)

    def send_text_message(self, to: str, body: str) -> None:
        """Send a plain text message to `to` (E.164 phone number), retrying transient failures."""
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
        headers = {"Authorization": f"Bearer {self._access_token}"}

        last_error: Exception | None = None
        for attempt in range(1, _MAX_RETRIES + 2):
            try:
                response = self._client.post(f"/{self._phone_number_id}/messages", json=payload, headers=headers)
                response.raise_for_status()
                return
            except httpx.HTTPError as exc:
                last_error = exc
                logger.warning("WhatsApp send attempt %d/%d failed: %s", attempt, _MAX_RETRIES + 1, exc)

        logger.error("Failed to send WhatsApp message to %s after %d attempts", to, _MAX_RETRIES + 1)
        if last_error is not None:
            raise last_error
