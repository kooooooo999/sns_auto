from datetime import datetime
from zoneinfo import ZoneInfo

from policy_pipeline.domain.source import SourceSnapshot
from policy_pipeline.normalization.chunker import PolicyChunker


SEOUL = ZoneInfo("Asia/Seoul")


def make_snapshot(body_text: str) -> SourceSnapshot:
    return SourceSnapshot(
        source_id="src_001",
        url="https://example.go.kr/policy/1",
        publisher="기관명",
        source_type="official",
        body_text=body_text,
        content_hash="sha256:1234567890abcdef",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )


def test_same_source_and_normalizer_produce_same_chunk_ids():
    chunker = PolicyChunker()
    snapshot = make_snapshot("지원금은 월 50만 원이다. 기간은 최대 6개월이다.")

    first = chunker.chunk(snapshot, "ko-policy-normalizer-v1")
    second = chunker.chunk(snapshot, "ko-policy-normalizer-v1")

    assert [item.chunk_id for item in first.chunks] == [
        item.chunk_id for item in second.chunks
    ]


def test_table_and_list_lines_keep_semantic_chunk_kinds():
    snapshot = make_snapshot("- 청년 대상\n지원 기간 | 최대 6개월")

    result = PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")

    assert [item.kind for item in result.chunks] == ["list_item", "table_row"]


def test_chunk_offsets_are_derived_from_normalized_body():
    snapshot = make_snapshot("  지원금은   월 50만 원이다.\r\n\r\n신청하세요.  ")

    result = PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")

    for chunk in result.chunks:
        selected = result.document.normalized_body_text[
            chunk.start_offset : chunk.end_offset
        ]
        assert selected == chunk.text
