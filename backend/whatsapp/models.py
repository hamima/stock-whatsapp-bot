"""Data types for WhatsApp messages."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InboundMessage:
    """A normalized inbound WhatsApp text message."""

    sender: str
    text: str
    message_id: str
