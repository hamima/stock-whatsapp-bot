"""Anthropic Claude API client wrapper."""
from __future__ import annotations

import logging

from anthropic import Anthropic

from config.settings import get_settings

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 1024


class ClaudeClient:
    """Thin wrapper around the Anthropic API used for all LLM-generated text.

    Centralizing this means swapping the configured model/API key (e.g. to
    the user's own personal Anthropic account) later requires no changes
    anywhere else in the codebase. `api_key`/`model`/`client` can all be
    injected explicitly, which is what tests do to avoid depending on real
    environment variables or making live API calls.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        client: Anthropic | None = None,
    ) -> None:
        self._client = client if client is not None else Anthropic(api_key=api_key or get_settings().anthropic_api_key)
        self._model = model if model is not None else get_settings().anthropic_model

    def complete(self, system_prompt: str, user_prompt: str, max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
        """Send a single-turn prompt and return the assistant's text reply."""
        return self._complete_with_messages(system_prompt, [{"role": "user", "content": user_prompt}], max_tokens)

    def complete_with_history(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> str:
        """Send a multi-turn conversation (list of {"role": ..., "content": ...}) and return the reply."""
        return self._complete_with_messages(system_prompt, messages, max_tokens)

    def _complete_with_messages(self, system_prompt: str, messages: list[dict[str, str]], max_tokens: int) -> str:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=messages,
            )
        except Exception:
            logger.exception("Anthropic API request failed")
            raise

        text_blocks = [block.text for block in response.content if block.type == "text"]
        return "\n".join(text_blocks).strip()
