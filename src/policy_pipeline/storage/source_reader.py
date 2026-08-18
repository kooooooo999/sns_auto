from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from policy_pipeline.domain.source import NormalizedDocument, SourceChunk, SourceSnapshot
from policy_pipeline.storage.models import (
    NormalizedDocumentRow,
    SourceChunkRow,
    SourceRecordRow,
)


class SourceReader:
    """Expose read-only source projections without changing persistence state."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_snapshot(self, source_id: str) -> SourceSnapshot | None:
        row = self._session.get(SourceRecordRow, source_id)
        if row is None:
            return None
        return SourceSnapshot(
            source_id=row.source_id,
            url=row.url,
            publisher=row.publisher,
            source_type=row.source_type,
            body_text=row.body_text,
            content_hash=row.content_hash,
            collected_at=datetime.fromisoformat(row.collected_at),
        )

    def get_document(self, normalized_document_id: str) -> NormalizedDocument | None:
        row = self._session.get(NormalizedDocumentRow, normalized_document_id)
        if row is None:
            return None
        return NormalizedDocument(
            normalized_document_id=row.normalized_document_id,
            source_id=row.source_id,
            source_content_hash=row.source_content_hash,
            normalizer_version=row.normalizer_version,
            normalized_content_hash=row.normalized_content_hash,
            normalized_body_text=row.normalized_body_text,
        )

    def get_latest_document(self, source_id: str) -> NormalizedDocument | None:
        statement = (
            select(NormalizedDocumentRow)
            .where(NormalizedDocumentRow.source_id == source_id)
            .order_by(
                NormalizedDocumentRow.normalization_seq.desc(),
                NormalizedDocumentRow.normalized_document_id.desc(),
            )
            .limit(1)
        )
        row = self._session.scalars(statement).one_or_none()
        if row is None:
            return None
        return self.get_document(row.normalized_document_id)

    def list_chunks(self, normalized_document_id: str) -> list[SourceChunk]:
        statement = (
            select(SourceChunkRow)
            .where(SourceChunkRow.normalized_document_id == normalized_document_id)
            .order_by(SourceChunkRow.start_offset, SourceChunkRow.chunk_id)
        )
        rows = self._session.scalars(statement).all()
        return [
            SourceChunk(
                chunk_id=row.chunk_id,
                normalized_document_id=row.normalized_document_id,
                kind=row.kind,
                text=row.text,
                start_offset=row.start_offset,
                end_offset=row.end_offset,
                page=row.page,
                locator=row.locator,
            )
            for row in rows
        ]
