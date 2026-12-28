"""SQLAlchemy ORM models for the bot's SQLite-backed persistence layer.

Schema:
- `watchlist`: ticker symbols the user is tracking.
- `risk_profile`: a single-row table holding the user's risk tolerance,
  time horizon, and sectors of interest, injected into LLM prompts.
- `conversation_messages`: the rolling message history used to give `/ask`
  short-term conversational memory.
- `alert_state`: per-symbol cooldown tracking for intraday price alerts.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    """Return the current UTC time. Used as the default for timestamp columns."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class WatchlistItem(Base):
    """A single ticker symbol the user is tracking."""

    __tablename__ = "watchlist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class RiskProfile(Base):
    """The user's risk profile configuration.

    Designed to hold exactly one row, since this is a single-user bot.
    """

    __tablename__ = "risk_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    risk_tolerance: Mapped[str] = mapped_column(String(32), nullable=False, default="moderate")
    time_horizon: Mapped[str] = mapped_column(String(32), nullable=False, default="swing")
    sectors_of_interest: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class ConversationMessage(Base):
    """A single message in the rolling conversation window used by `/ask`."""

    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class AlertState(Base):
    """Tracks the last time an intraday alert was sent for a symbol (for cooldown)."""

    __tablename__ = "alert_state"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    last_alerted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_change_percent: Mapped[float] = mapped_column(Float, nullable=False)
