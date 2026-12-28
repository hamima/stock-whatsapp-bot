"""Data access for intraday alert cooldown tracking."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from db.models import AlertState

DEFAULT_COOLDOWN = timedelta(hours=2)


class AlertStateRepository:
    """Encapsulates database access for per-symbol intraday alert cooldowns."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def is_in_cooldown(self, symbol: str, cooldown: timedelta = DEFAULT_COOLDOWN) -> bool:
        """Return True if an alert was already sent for this symbol within the cooldown window."""
        state = self._session.get(AlertState, symbol.strip().upper())
        if state is None:
            return False
        last_alerted_at = self._as_aware_utc(state.last_alerted_at)
        return datetime.now(timezone.utc) - last_alerted_at < cooldown

    def record_alert(self, symbol: str, change_percent: float) -> AlertState:
        """Record that an alert was just sent for a symbol, resetting its cooldown."""
        normalized = symbol.strip().upper()
        state = self._session.get(AlertState, normalized)
        now = datetime.now(timezone.utc)
        if state is None:
            state = AlertState(symbol=normalized, last_alerted_at=now, last_change_percent=change_percent)
            self._session.add(state)
        else:
            state.last_alerted_at = now
            state.last_change_percent = change_percent
        self._session.flush()
        return state

    @staticmethod
    def _as_aware_utc(value: datetime) -> datetime:
        """Ensure a datetime is timezone-aware, assuming UTC if it isn't.

        SQLite does not preserve timezone info across a round-trip even for a
        `DateTime(timezone=True)` column, so values read back from the
        database can come back naive even though they were always written as
        UTC. Every datetime this repository writes is UTC, so a naive value
        read back is safely re-attached to `timezone.utc`.
        """
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
