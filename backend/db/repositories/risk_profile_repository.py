"""Data access for the single-row risk profile table."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import RiskProfile

DEFAULT_RISK_TOLERANCE = "moderate"
DEFAULT_TIME_HORIZON = "swing"


class RiskProfileRepository:
    """Encapsulates all database access for the user's risk profile.

    The table is designed to hold exactly one row (this is a single-user bot).
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_or_create(self) -> RiskProfile:
        """Return the existing risk profile, creating a default one if none exists."""
        stmt = select(RiskProfile).limit(1)
        profile = self._session.execute(stmt).scalar_one_or_none()
        if profile is None:
            profile = RiskProfile(
                risk_tolerance=DEFAULT_RISK_TOLERANCE,
                time_horizon=DEFAULT_TIME_HORIZON,
                sectors_of_interest="",
            )
            self._session.add(profile)
            self._session.flush()
        return profile

    def update(
        self,
        *,
        risk_tolerance: str | None = None,
        time_horizon: str | None = None,
        sectors_of_interest: str | None = None,
    ) -> RiskProfile:
        """Update one or more fields of the risk profile and return it."""
        profile = self.get_or_create()
        if risk_tolerance is not None:
            profile.risk_tolerance = risk_tolerance
        if time_horizon is not None:
            profile.time_horizon = time_horizon
        if sectors_of_interest is not None:
            profile.sectors_of_interest = sectors_of_interest
        self._session.flush()
        return profile
