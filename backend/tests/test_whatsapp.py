"""Unit tests for the WhatsApp integration: access control, payload parsing, and the webhook router.

The webhook router tests use FastAPI's TestClient with an injected fake
outbound messenger, so no live network calls are made.
"""
from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config.settings import Settings
from whatsapp.access_control import is_allowed_sender, normalize_phone_number
from whatsapp.console_client import ConsoleWhatsAppClient
from whatsapp.models import InboundMessage
from whatsapp.webhook import create_webhook_router, parse_inbound_messages


class TestNormalizePhoneNumber:
    def test_strips_formatting_characters(self) -> None:
        assert normalize_phone_number("+31 6 1234 5678") == "+31612345678"

    def test_adds_leading_plus_if_missing(self) -> None:
        assert normalize_phone_number("31612345678") == "+31612345678"


class TestIsAllowedSender:
    def test_matches_despite_formatting_differences(self) -> None:
        assert is_allowed_sender("31612345678", "+31 6 1234 5678") is True

    def test_rejects_different_number(self) -> None:
        assert is_allowed_sender("31698765432", "+31612345678") is False


_SAMPLE_PAYLOAD: dict[str, Any] = {
    "object": "whatsapp_business_account",
    "entry": [
        {
            "id": "1",
            "changes": [
                {
                    "value": {
                        "messaging_product": "whatsapp",
                        "messages": [
                            {
                                "from": "31612345678",
                                "id": "wamid.ABC",
                                "type": "text",
                                "text": {"body": "/brief"},
                            }
                        ],
                    },
                    "field": "messages",
                }
            ],
        }
    ],
}


class TestParseInboundMessages:
    def test_extracts_text_messages(self) -> None:
        messages = parse_inbound_messages(_SAMPLE_PAYLOAD)

        assert messages == [InboundMessage(sender="31612345678", text="/brief", message_id="wamid.ABC")]

    def test_ignores_non_text_messages(self) -> None:
        payload = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {"from": "31612345678", "id": "wamid.X", "type": "image"},
                                ]
                            }
                        }
                    ]
                }
            ]
        }

        assert parse_inbound_messages(payload) == []

    def test_handles_empty_payload(self) -> None:
        assert parse_inbound_messages({}) == []


class _FakeWhatsAppClient:
    def __init__(self) -> None:
        self.sent_messages: list[tuple[str, str]] = []

    def send_text_message(self, to: str, body: str) -> None:
        self.sent_messages.append((to, body))


class TestWebhookRouter:
    ALLOWED_NUMBER = "31612345678"

    def _build_client(self, fake_whatsapp: _FakeWhatsAppClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
        monkeypatch.setattr(
            "whatsapp.webhook.get_settings",
            lambda: Settings(
                whatsapp_cloud_api_token="token",
                whatsapp_phone_number_id="id",
                whatsapp_verify_token="verify-token",
                allowed_phone_number=self.ALLOWED_NUMBER,
                finnhub_api_key="x",
                alphavantage_api_key="x",
                anthropic_api_key="x",
            ),
        )
        router = create_webhook_router(whatsapp_client=fake_whatsapp)
        app = FastAPI()
        app.include_router(router)
        return TestClient(app)

    def test_verification_handshake_succeeds_with_correct_token(self, monkeypatch: pytest.MonkeyPatch) -> None:
        client = self._build_client(_FakeWhatsAppClient(), monkeypatch)

        response = client.get(
            "/webhook",
            params={"hub.mode": "subscribe", "hub.verify_token": "verify-token", "hub.challenge": "12345"},
        )

        assert response.status_code == 200
        assert response.text == "12345"

    def test_verification_handshake_rejects_wrong_token(self, monkeypatch: pytest.MonkeyPatch) -> None:
        client = self._build_client(_FakeWhatsAppClient(), monkeypatch)

        response = client.get(
            "/webhook",
            params={"hub.mode": "subscribe", "hub.verify_token": "wrong-token", "hub.challenge": "12345"},
        )

        assert response.status_code == 403

    def test_allowed_sender_gets_a_reply(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake_whatsapp = _FakeWhatsAppClient()
        client = self._build_client(fake_whatsapp, monkeypatch)

        client.post("/webhook", json=_SAMPLE_PAYLOAD)

        assert fake_whatsapp.sent_messages == [(self.ALLOWED_NUMBER, "Got it: /brief")]

    def test_non_allowlisted_sender_gets_no_reply(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake_whatsapp = _FakeWhatsAppClient()
        client = self._build_client(fake_whatsapp, monkeypatch)
        payload = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {"from": "999999999", "id": "wamid.Y", "type": "text", "text": {"body": "hi"}}
                                ]
                            }
                        }
                    ]
                }
            ]
        }

        client.post("/webhook", json=payload)

        assert fake_whatsapp.sent_messages == []


class TestConsoleWhatsAppClient:
    def test_logs_and_prints_the_message(self, capsys: pytest.CaptureFixture[str]) -> None:
        client = ConsoleWhatsAppClient()

        client.send_text_message(to="+31612345678", body="Hello from the bot")

        captured = capsys.readouterr()
        assert "+31612345678" in captured.out
        assert "Hello from the bot" in captured.out
