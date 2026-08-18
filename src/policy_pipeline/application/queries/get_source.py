from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from policy_pipeline.domain.source import SourceChunk, SourceSnapshot
from policy_pipeline.normalization.korean_numbers import NumberMention, number_mentions
from policy_pipeline.storage.source_reader import SourceReader


class SourceView(BaseModel):
    model_config = ConfigDict(frozen=True)

    snapshot: SourceSnapshot
    normalized_document_id: str
    normalizer_version: str
    chunks: tuple[SourceChunk, ...]
    mentions: tuple[NumberMention, ...]


class GetSourceHandler:
    def __init__(self, reader: SourceReader) -> None:
        self._reader = reader

    def handle(self, source_id: str) -> SourceView | None:
        snapshot = self._reader.get_snapshot(source_id)
        document = self._reader.get_latest_document(source_id)
        if snapshot is None or document is None:
            return None
        chunks = self._reader.list_chunks(document.normalized_document_id)
        return SourceView(
            snapshot=snapshot,
            normalized_document_id=document.normalized_document_id,
            normalizer_version=document.normalizer_version,
            chunks=tuple(chunks),
            mentions=tuple(
                mention
                for chunk in chunks
                for mention in number_mentions(chunk)
            ),
        )
