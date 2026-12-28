"""Repository classes providing data access for each persisted entity.

Each repository takes a SQLAlchemy `Session` in its constructor and exposes
plain methods for the operations the rest of the app needs - callers never
write raw queries themselves.
"""
from db.repositories.alert_state_repository import AlertStateRepository
from db.repositories.conversation_repository import ConversationRepository
from db.repositories.risk_profile_repository import RiskProfileRepository
from db.repositories.watchlist_repository import WatchlistRepository

__all__ = [
    "AlertStateRepository",
    "ConversationRepository",
    "RiskProfileRepository",
    "WatchlistRepository",
]
