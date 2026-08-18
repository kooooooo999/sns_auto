from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from policy_pipeline.domain.source import SourceSnapshot
from policy_pipeline.normalization.chunker import PolicyChunker
from policy_pipeline.storage.source_writer import SourceWriter


class IngestSource(BaseModel):
    model_config = ConfigDict(frozen=True)

    snapshot: SourceSnapshot
    normalizer_version: str = "ko-policy-normalizer-v1"


class IngestedSource(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_id: str
    normalized_document_id: str
    chunk_ids: tuple[str, ...]


class IngestSourceHandler:
    def __init__(self, writer: SourceWriter, chunker: PolicyChunker) -> None:
        self._writer = writer
        self._chunker = chunker

    def handle(self, command: IngestSource) -> IngestedSource:
        result = self._chunker.chunk(
            command.snapshot,
            command.normalizer_version,
        )
        self._writer.insert_snapshot(command.snapshot)
        self._writer.insert_document(result.document, result.chunks)
        return IngestedSource(
            source_id=command.snapshot.source_id,
            normalized_document_id=result.document.normalized_document_id,
            chunk_ids=tuple(chunk.chunk_id for chunk in result.chunks),
        )
