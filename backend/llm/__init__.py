"""LLM-powered brief and analysis engine: trader persona prompts and the Claude client."""
from llm.claude_client import ClaudeClient
from llm.prompts import (
    DISCLAIMER,
    TRADER_SYSTEM_PROMPT,
    build_ask_prompt,
    build_brief_prompt,
    build_deepdive_prompt,
    build_news_reply,
    build_price_reply,
    ensure_disclaimer,
)

__all__ = [
    "ClaudeClient",
    "DISCLAIMER",
    "TRADER_SYSTEM_PROMPT",
    "build_ask_prompt",
    "build_brief_prompt",
    "build_deepdive_prompt",
    "build_news_reply",
    "build_price_reply",
    "ensure_disclaimer",
]
