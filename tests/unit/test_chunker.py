from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from policy_pipeline.domain.source import SourceSnapshot
from policy_pipeline.normalization.chunker import PolicyChunker


SEOUL = ZoneInfo("Asia/Seoul")


def make_snapshot(
    body_text: str,
    *,
    source_id: str = "src_001",
) -> SourceSnapshot:
    return SourceSnapshot(
        source_id=source_id,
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


def test_identical_bytes_from_different_sources_have_distinct_chunk_ids():
    chunker = PolicyChunker()
    first = chunker.chunk(
        make_snapshot("같은 본문", source_id="src_A"),
        "ko-policy-normalizer-v1",
    )
    second = chunker.chunk(
        make_snapshot("같은 본문", source_id="src_B"),
        "ko-policy-normalizer-v1",
    )

    assert first.document.normalized_document_id != second.document.normalized_document_id
    assert first.chunks[0].chunk_id != second.chunks[0].chunk_id


def test_full_normalizer_identity_is_part_of_document_id():
    chunker = PolicyChunker()
    snapshot = make_snapshot("같은 본문")

    first = chunker.chunk(snapshot, "ko-policy-normalizer-v1")
    second = chunker.chunk(snapshot, "other-normalizer-v1")

    assert first.document.normalized_document_id != second.document.normalized_document_id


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


def test_pdf_page_chunks_preserve_one_based_page_numbers():
    snapshot = make_snapshot("첫 페이지\f둘째 페이지")

    result = PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")

    assert [(chunk.kind, chunk.page) for chunk in result.chunks] == [
        ("pdf_page", 1),
        ("pdf_page", 2),
    ]


def test_consecutive_headings_do_not_consume_each_other_as_paragraphs():
    snapshot = make_snapshot("# 개요\n## 지원 대상\n신청 조건 본문")

    result = PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")

    assert [(chunk.kind, chunk.text) for chunk in result.chunks] == [
        ("heading_paragraph", "# 개요"),
        ("heading_paragraph", "## 지원 대상\n신청 조건 본문"),
    ]


@pytest.mark.parametrize(
    ("following_line", "following_kind"),
    [
        ("- 월 50만 원 지원", "list_item"),
        ("지원 대상 | 만 19세", "table_row"),
    ],
)
def test_heading_does_not_consume_structured_following_line(
    following_line,
    following_kind,
):
    snapshot = make_snapshot(f"# 2026년 청년 지원 사업\n{following_line}")

    result = PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")

    assert [(chunk.kind, chunk.text) for chunk in result.chunks] == [
        ("heading_paragraph", "# 2026년 청년 지원 사업"),
        (following_kind, following_line),
    ]


def test_whitespace_only_source_is_rejected_before_persistence():
    snapshot = make_snapshot(" \n\t ")

    with pytest.raises(ValueError, match="no semantic content"):
        PolicyChunker().chunk(snapshot, "ko-policy-normalizer-v1")
