"""Data access for the rolling `/ask` conversation history."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from db.models import ConversationMessage

DEFAULT_WINDOW_SIZE = 10
DEFAULT_INACTIVITY_RESET = timedelta(hours=2)


class ConversationRepository:
    """Encapsulates all database access for the `/ask` rolling conversation window."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add_message(self, role: str, content: str) -> ConversationMessage:
        """Append a message (role is 'user' or 'assistant') to the conversation history."""
        message = ConversationMessage(role=role, content=content)
        self._session.add(message)
        self._session.flush()
        return message

    def recent_messages(
        self,
        limit: int = DEFAULT_WINDOW_SIZE,
        max_age: timedelta = DEFAULT_INACTIVITY_RESET,
    ) -> list[ConversationMessage]:
        """Return up to `limit` most recent messages newer than `max_age`, oldest first.

        Older messages are treated as out of context (the conversation is
        considered reset after a period of inactivity) but are not deleted
        here; use `prune_expired` for that.
        """
        cutoff = datetime.now(timezone.utc) - max_age
        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.created_at >= cutoff)
            .order_by(ConversationMessage.created_at.desc())
            .limit(limit)
        )
        messages = list(self._session.execute(stmt).scalars().all())
        return list(reversed(messages))

    def prune_expired(self, max_age: timedelta = DEFAULT_INACTIVITY_RESET) -> int:
        """Delete messages older than `max_age`. Returns the number of rows deleted."""
        cutoff = datetime.now(timezone.utc) - max_age
        stmt = delete(ConversationMessage).where(ConversationMessage.created_at < cutoff)
        result = self._session.execute(stmt)
        return result.rowcount or 0
