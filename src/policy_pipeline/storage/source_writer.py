from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from policy_pipeline.domain.source import (
    ImmutableRecordConflict,
    NormalizedDocument,
    SourceChunk,
    SourceSnapshot,
)
from policy_pipeline.storage.models import (
    NormalizedDocumentRow,
    SourceChunkRow,
    SourceRecordRow,
)


class SourceWriter:
    """Persist new immutable source data inside the caller's transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def insert_snapshot(self, snapshot: SourceSnapshot) -> None:
        existing = self._session.get(SourceRecordRow, snapshot.source_id)
        if existing is not None:
            if _same_snapshot(existing, snapshot):
                return
            raise ImmutableRecordConflict(
                f"source_id {snapshot.source_id!r} already has different content"
            )

        self._session.add(
            SourceRecordRow(
                source_id=snapshot.source_id,
                url=snapshot.url,
                publisher=snapshot.publisher,
                source_type=snapshot.source_type,
                body_text=snapshot.body_text,
                content_hash=snapshot.content_hash,
                collected_at=snapshot.collected_at.isoformat(),
            )
        )
        # Flush establishes the parent key before a document is inserted in the
        # same transaction; commit remains the command handler's responsibility.
        self._session.flush()

    def insert_document(
        self,
        document: NormalizedDocument,
        chunks: Sequence[SourceChunk],
    ) -> None:
        self._session.add(
            NormalizedDocumentRow(
                normalized_document_id=document.normalized_document_id,
                source_id=document.source_id,
                source_content_hash=document.source_content_hash,
                normalizer_version=document.normalizer_version,
                normalized_content_hash=document.normalized_content_hash,
                normalized_body_text=document.normalized_body_text,
            )
        )
        self._session.flush()
        self._session.add_all(
            SourceChunkRow(
                chunk_id=chunk.chunk_id,
                normalized_document_id=chunk.normalized_document_id,
                kind=chunk.kind,
                text=chunk.text,
                start_offset=chunk.start_offset,
                end_offset=chunk.end_offset,
                page=chunk.page,
                locator=chunk.locator,
            )
            for chunk in chunks
        )


def _same_snapshot(row: SourceRecordRow, snapshot: SourceSnapshot) -> bool:
    return (
        row.url == snapshot.url
        and row.publisher == snapshot.publisher
        and row.source_type == snapshot.source_type
        and row.body_text == snapshot.body_text
        and row.content_hash == snapshot.content_hash
        and row.collected_at == snapshot.collected_at.isoformat()
    )
