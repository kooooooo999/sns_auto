from __future__ import annotations

from sqlalchemy.orm import Session

from policy_pipeline.domain.facts import VerifiedFact
from policy_pipeline.storage.models import VerifiedFactRow


class FactReader:
    """Reconstruct immutable facts without exposing persistence rows."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, fact_id: str) -> VerifiedFact | None:
        row = self._session.get(VerifiedFactRow, fact_id)
        if row is None:
            return None
        return VerifiedFact.model_validate_json(row.canonical_json)
