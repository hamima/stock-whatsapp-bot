"""Unit tests for the SQLite repository classes."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from db.repositories.alert_state_repository import AlertStateRepository
from db.repositories.conversation_repository import ConversationRepository
from db.repositories.risk_profile_repository import RiskProfileRepository
from db.repositories.watchlist_repository import WatchlistRepository


class TestWatchlistRepository:
    def test_add_normalizes_and_deduplicates(self, db_session: Session) -> None:
        repo = WatchlistRepository(db_session)

        repo.add("aapl")
        repo.add("AAPL")

        symbols = [item.symbol for item in repo.list_all()]
        assert symbols == ["AAPL"]

    def test_remove_returns_false_when_absent(self, db_session: Session) -> None:
        repo = WatchlistRepository(db_session)

        assert repo.remove("TSLA") is False

    def test_add_then_remove(self, db_session: Session) -> None:
        repo = WatchlistRepository(db_session)
        repo.add("MSFT")

        removed = repo.remove("msft")

        assert removed is True
        assert repo.list_all() == []


class TestRiskProfileRepository:
    def test_get_or_create_returns_defaults(self, db_session: Session) -> None:
        repo = RiskProfileRepository(db_session)

        profile = repo.get_or_create()

        assert profile.risk_tolerance == "moderate"
        assert profile.time_horizon == "swing"

    def test_get_or_create_is_idempotent(self, db_session: Session) -> None:
        repo = RiskProfileRepository(db_session)

        first = repo.get_or_create()
        second = repo.get_or_create()

        assert first.id == second.id

    def test_update_changes_requested_fields_only(self, db_session: Session) -> None:
        repo = RiskProfileRepository(db_session)
        repo.get_or_create()

        updated = repo.update(risk_tolerance="aggressive")

        assert updated.risk_tolerance == "aggressive"
        assert updated.time_horizon == "swing"


class TestConversationRepository:
    def test_recent_messages_respects_limit_and_order(self, db_session: Session) -> None:
        repo = ConversationRepository(db_session)
        for i in range(15):
            repo.add_message("user", f"message {i}")

        recent = repo.recent_messages(limit=10)

        assert len(recent) == 10
        assert recent[0].content == "message 5"
        assert recent[-1].content == "message 14"

    def test_recent_messages_excludes_old_messages(self, db_session: Session) -> None:
        repo = ConversationRepository(db_session)
        repo.add_message("user", "old message")

        recent = repo.recent_messages(max_age=timedelta(seconds=-1))

        assert recent == []


class TestAlertStateRepository:
    def test_is_in_cooldown_false_when_never_alerted(self, db_session: Session) -> None:
        repo = AlertStateRepository(db_session)

        assert repo.is_in_cooldown("AAPL") is False

    def test_is_in_cooldown_true_immediately_after_recording(self, db_session: Session) -> None:
        repo = AlertStateRepository(db_session)
        repo.record_alert("AAPL", 3.5)

        assert repo.is_in_cooldown("AAPL") is True

    def test_is_in_cooldown_false_after_window_expires(self, db_session: Session) -> None:
        repo = AlertStateRepository(db_session)
        repo.record_alert("AAPL", 3.5)

        assert repo.is_in_cooldown("AAPL", cooldown=timedelta(seconds=-1)) is False
