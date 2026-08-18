from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from policy_pipeline.domain.source import (
    ChunkDocumentMismatch,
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
        foreign_chunk = next(
            (
                chunk
                for chunk in chunks
                if chunk.normalized_document_id != document.normalized_document_id
            ),
            None,
        )
        if foreign_chunk is not None:
            raise ChunkDocumentMismatch(
                f"chunk {foreign_chunk.chunk_id!r} does not belong to "
                f"document {document.normalized_document_id!r}"
            )

        existing = self._session.get(
            NormalizedDocumentRow,
            document.normalized_document_id,
        )
        if existing is not None:
            existing_chunks = self._session.scalars(
                select(SourceChunkRow)
                .where(
                    SourceChunkRow.normalized_document_id
                    == document.normalized_document_id
                )
                .order_by(SourceChunkRow.start_offset, SourceChunkRow.chunk_id)
            ).all()
            if _same_document(existing, document) and _same_chunks(
                existing_chunks,
                chunks,
            ):
                return
            raise ImmutableRecordConflict(
                "normalized_document_id "
                f"{document.normalized_document_id!r} already has different content"
            )

        self._session.add(
            NormalizedDocumentRow(
                normalized_document_id=document.normalized_document_id,
                source_id=document.source_id,
                normalization_seq=self._next_normalization_seq(document.source_id),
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

    def _next_normalization_seq(self, source_id: str) -> int:
        current = self._session.scalar(
            select(func.max(NormalizedDocumentRow.normalization_seq)).where(
                NormalizedDocumentRow.source_id == source_id
            )
        )
        return (current or 0) + 1


def _same_snapshot(row: SourceRecordRow, snapshot: SourceSnapshot) -> bool:
    return (
        row.url == snapshot.url
        and row.publisher == snapshot.publisher
        and row.source_type == snapshot.source_type
        and row.body_text == snapshot.body_text
        and row.content_hash == snapshot.content_hash
        and row.collected_at == snapshot.collected_at.isoformat()
    )


def _same_document(
    row: NormalizedDocumentRow,
    document: NormalizedDocument,
) -> bool:
    return (
        row.source_id == document.source_id
        and row.source_content_hash == document.source_content_hash
        and row.normalizer_version == document.normalizer_version
        and row.normalized_content_hash == document.normalized_content_hash
        and row.normalized_body_text == document.normalized_body_text
    )


def _same_chunks(
    rows: Sequence[SourceChunkRow],
    chunks: Sequence[SourceChunk],
) -> bool:
    expected = sorted(chunks, key=lambda item: (item.start_offset, item.chunk_id))
    if len(rows) != len(expected):
        return False
    return all(
        row.chunk_id == chunk.chunk_id
        and row.kind == chunk.kind
        and row.text == chunk.text
        and row.start_offset == chunk.start_offset
        and row.end_offset == chunk.end_offset
        and row.page == chunk.page
        and row.locator == chunk.locator
        for row, chunk in zip(rows, expected, strict=True)
    )
