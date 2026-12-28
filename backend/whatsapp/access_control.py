"""Sender allowlist enforcement for the WhatsApp bot."""
from __future__ import annotations

import re


def normalize_phone_number(phone_number: str) -> str:
    """Normalize a phone number for comparison by stripping non-digit characters except a leading '+'."""
    digits = re.sub(r"[^\d]", "", phone_number)
    return f"+{digits}"


def is_allowed_sender(sender: str, allowed_phone_number: str) -> bool:
    """Return True if `sender` matches the single allowlisted phone number.

    Both values are normalized (digits only, with a leading '+') before
    comparing, so formatting differences (e.g. WhatsApp sending numbers
    without a '+' prefix) don't cause false rejections.
    """
    return normalize_phone_number(sender) == normalize_phone_number(allowed_phone_number)
