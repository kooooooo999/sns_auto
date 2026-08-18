from __future__ import annotations

import hashlib
import json

from sqlalchemy.orm import Session

from policy_pipeline.domain.facts import VerifiedFact
from policy_pipeline.domain.source import ImmutableRecordConflict
from policy_pipeline.storage.models import VerifiedFactRow


class FactWriter:
    """Append verified facts without allowing historical payload mutation."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def insert(self, fact: VerifiedFact) -> None:
        canonical_json = _canonical_json(fact)
        existing = self._session.get(VerifiedFactRow, fact.fact_id)
        if existing is not None:
            if existing.canonical_json == canonical_json:
                return
            raise ImmutableRecordConflict(
                f"fact_id {fact.fact_id!r} already has different content"
            )

        self._session.add(
            VerifiedFactRow(
                fact_id=fact.fact_id,
                normalized_document_id=fact.normalized_document_id,
                policy_name=fact.policy_name,
                verification_status=fact.verification_status,
                canonical_json=canonical_json,
                content_hash=_sha256(canonical_json),
            )
        )
        self._session.flush()


def _canonical_json(fact: VerifiedFact) -> str:
    return json.dumps(
        fact.model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _sha256(text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"
