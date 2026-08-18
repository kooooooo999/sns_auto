from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from policy_pipeline.domain.facts import FactDraft, FactVerifier, VerifiedFact
from policy_pipeline.storage.fact_writer import FactWriter
from policy_pipeline.storage.source_reader import SourceReader


class VerifyFact(BaseModel):
    model_config = ConfigDict(frozen=True)

    draft: FactDraft


class VerifyFactHandler:
    def __init__(
        self,
        source_reader: SourceReader,
        verifier: FactVerifier,
        fact_writer: FactWriter,
    ) -> None:
        self._source_reader = source_reader
        self._verifier = verifier
        self._fact_writer = fact_writer

    def handle(self, command: VerifyFact) -> VerifiedFact:
        chunks = self._source_reader.list_chunks(
            command.draft.normalized_document_id
        )
        # The verifier receives only persisted chunks, so a caller cannot
        # smuggle an LLM-authored quote or offset into verified evidence.
        chunk_index = {chunk.chunk_id: chunk for chunk in chunks}
        verified = self._verifier.verify(command.draft, chunk_index)
        self._fact_writer.insert(verified)
        return verified
