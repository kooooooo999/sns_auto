from __future__ import annotations

from policy_pipeline.domain.facts import VerifiedFact
from policy_pipeline.storage.fact_reader import FactReader


class GetFactHandler:
    def __init__(self, reader: FactReader) -> None:
        self._reader = reader

    def handle(self, fact_id: str) -> VerifiedFact | None:
        return self._reader.get(fact_id)
