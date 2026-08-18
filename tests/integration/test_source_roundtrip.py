from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from policy_pipeline.domain.source import (
    ImmutableRecordConflict,
    NormalizedDocument,
    SourceChunk,
    SourceSnapshot,
)
from policy_pipeline.storage.source_reader import SourceReader
from policy_pipeline.storage.source_writer import SourceWriter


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
