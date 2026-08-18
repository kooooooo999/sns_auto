import pytest

from policy_pipeline.normalization.korean_numbers import (
    UnsupportedNumberFormat,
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
