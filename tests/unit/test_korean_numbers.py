import pytest

from policy_pipeline.domain.source import SourceChunk
from policy_pipeline.normalization.korean_numbers import (
    UnsupportedNumberFormat,
    number_mentions,
    numeric_values,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("월 50만 원", 500_000),
        ("월 500,000원", 500_000),
        ("월 500000원", 500_000),
        ("총 1억 원", 100_000_000),
        ("최대 6개월", 6),
    ],
)
def test_numeric_values_normalize_equivalent_amounts(text, expected):
    assert expected in numeric_values(text)


def test_numeric_values_does_not_guess_compound_korean_units():
    with pytest.raises(UnsupportedNumberFormat):
        numeric_values("1억 2천만 원")


@pytest.mark.parametrize("text", ["1.5억 원", "지원율 6.5%"])
def test_numeric_values_reject_decimal_contexts(text):
    with pytest.raises(UnsupportedNumberFormat):
        numeric_values(text)


def test_korean_unit_does_not_attach_across_a_line_break():
    assert numeric_values("50\n만") == {50}


@pytest.mark.parametrize("text", ["1,0000원", "월 5,0원"])
def test_numeric_values_reject_malformed_comma_groups(text):
    with pytest.raises(UnsupportedNumberFormat):
        numeric_values(text)


def test_sentence_period_does_not_hide_a_terminal_integer():
    assert numeric_values("월 지원금은 500000.") == {500_000}


def test_number_mentions_have_stable_ids_dimensions_and_global_offsets():
    chunk = SourceChunk(
        chunk_id="ndoc:s0001",
        normalized_document_id="ndoc",
        kind="sentence",
        text="2026년 월 50만 원, 최대 6개월.",
        start_offset=100,
        end_offset=122,
    )

    mentions = number_mentions(chunk)

    assert [
        (
            mention.mention_id,
            mention.value,
            mention.dimension,
            mention.raw_text,
            mention.start_offset,
            mention.end_offset,
        )
        for mention in mentions
    ] == [
        ("ndoc:s0001:n0001", 2026, "year", "2026년", 100, 105),
        ("ndoc:s0001:n0002", 500_000, "currency", "50만 원", 108, 113),
        ("ndoc:s0001:n0003", 6, "months", "6개월", 118, 121),
    ]
