from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from policy_pipeline.application.commands.ingest_source import (
    IngestSource,
    IngestSourceHandler,
)
from policy_pipeline.application.queries.get_source import GetSourceHandler
from policy_pipeline.domain.source import (
    ImmutableRecordConflict,
    NormalizedDocument,
    SourceChunk,
    SourceSnapshot,
)
from policy_pipeline.storage.source_reader import SourceReader
from policy_pipeline.storage.source_writer import SourceWriter
from policy_pipeline.normalization.chunker import PolicyChunker


SEOUL = ZoneInfo("Asia/Seoul")


def test_source_roundtrip_preserves_document_and_chunk_identity(db_session):
    text = "지원금은 월 50만 원이다."
    snapshot = SourceSnapshot(
        source_id="src_001",
        url="https://example.go.kr/policy/1",
        publisher="기관명",
        source_type="official",
        body_text=text,
        content_hash="sha256:raw",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    document = NormalizedDocument(
        normalized_document_id="ndoc_src_001_v1",
        source_id=snapshot.source_id,
        source_content_hash=snapshot.content_hash,
        normalizer_version="ko-policy-normalizer-v1",
        normalized_content_hash="sha256:normalized",
        normalized_body_text=text,
    )
    chunk = SourceChunk(
        chunk_id="raw:v1:s0001",
        normalized_document_id=document.normalized_document_id,
        kind="sentence",
        text=text,
        start_offset=0,
        end_offset=len(text),
    )
    writer = SourceWriter(db_session)
    reader = SourceReader(db_session)

    writer.insert_snapshot(snapshot)
    writer.insert_document(document, [chunk])
    db_session.commit()

    assert reader.get_snapshot(snapshot.source_id) == snapshot
    assert reader.get_document(document.normalized_document_id) == document
    assert reader.list_chunks(document.normalized_document_id) == [chunk]


def test_reusing_source_id_with_different_content_is_rejected(db_session):
    original = SourceSnapshot(
        source_id="src_001",
        url="https://example.go.kr/policy/1",
        publisher="기관명",
        source_type="official",
        body_text="기존 본문",
        content_hash="sha256:original",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    changed = original.model_copy(
        update={"body_text": "변경 본문", "content_hash": "sha256:changed"}
    )
    writer = SourceWriter(db_session)
    writer.insert_snapshot(original)
    db_session.commit()

    with pytest.raises(ImmutableRecordConflict):
        writer.insert_snapshot(changed)


def test_ingest_command_writes_and_query_returns_a_read_model(db_session):
    snapshot = SourceSnapshot(
        source_id="src_command_001",
        url="https://example.go.kr/policy/command",
        publisher="기관명",
        source_type="official",
        body_text="지원금은 월 50만 원이다.",
        content_hash="sha256:command001",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    command_handler = IngestSourceHandler(SourceWriter(db_session), PolicyChunker())
    query_handler = GetSourceHandler(SourceReader(db_session))

    result = command_handler.handle(IngestSource(snapshot=snapshot))
    db_session.commit()
    view = query_handler.handle(result.source_id)

    assert view is not None
    assert view.normalized_document_id == result.normalized_document_id
    assert tuple(chunk.chunk_id for chunk in view.chunks) == result.chunk_ids
    assert [(mention.value, mention.dimension) for mention in view.mentions] == [
        (500_000, "currency")
    ]


def test_retrying_the_same_ingest_command_is_idempotent(db_session):
    snapshot = SourceSnapshot(
        source_id="src_retry_001",
        url="https://example.go.kr/policy/retry",
        publisher="기관명",
        source_type="official",
        body_text="지원금은 월 50만 원이다.",
        content_hash="sha256:retry001",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    handler = IngestSourceHandler(SourceWriter(db_session), PolicyChunker())
    command = IngestSource(snapshot=snapshot)

    first = handler.handle(command)
    db_session.commit()
    second = handler.handle(command)
    db_session.commit()

    assert second == first
    assert len(SourceReader(db_session).list_chunks(first.normalized_document_id)) == 1


def test_latest_document_uses_insert_revision_instead_of_lexical_id(db_session):
    snapshot = SourceSnapshot(
        source_id="src_revision_001",
        url="https://example.go.kr/policy/revision",
        publisher="기관명",
        source_type="official",
        body_text="본문",
        content_hash="sha256:revision001",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    writer = SourceWriter(db_session)
    writer.insert_snapshot(snapshot)
    for version in ("v2", "v10"):
        writer.insert_document(
            NormalizedDocument(
                normalized_document_id=f"ndoc_src_revision_001_{version}",
                source_id=snapshot.source_id,
                source_content_hash=snapshot.content_hash,
                normalizer_version=version,
                normalized_content_hash=f"sha256:{version}",
                normalized_body_text=version,
            ),
            [],
        )
    db_session.commit()

    latest = SourceReader(db_session).get_latest_document(snapshot.source_id)

    assert latest is not None
    assert latest.normalizer_version == "v10"


def test_document_rejects_a_chunk_owned_by_another_document(db_session):
    snapshot = SourceSnapshot(
        source_id="src_chunk_owner",
        url="https://example.go.kr/policy/owner",
        publisher="기관명",
        source_type="official",
        body_text="지원금은 50만 원이다.",
        content_hash="sha256:owner",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    document = NormalizedDocument(
        normalized_document_id="ndoc_owner",
        source_id=snapshot.source_id,
        source_content_hash=snapshot.content_hash,
        normalizer_version="v1",
        normalized_content_hash="sha256:normalized-owner",
        normalized_body_text=snapshot.body_text,
    )
    foreign_chunk = SourceChunk(
        chunk_id="ndoc_other:s0001",
        normalized_document_id="ndoc_other",
        kind="sentence",
        text=snapshot.body_text,
        start_offset=0,
        end_offset=len(snapshot.body_text),
    )
    writer = SourceWriter(db_session)
    writer.insert_snapshot(snapshot)

    with pytest.raises(ValueError, match="does not belong"):
        writer.insert_document(document, [foreign_chunk])

    assert SourceReader(db_session).get_document(document.normalized_document_id) is None
