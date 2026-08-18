from __future__ import annotations

import re


class UnsupportedNumberFormat(ValueError):
    """The text needs a number parser rule instead of a best-effort guess."""


_NUMBER_PATTERN = re.compile(
    r"(?<![\d,.])(\d[\d,]*)(?![\d,.])[ \t]*(억|만)?"
)
_DECIMAL_PATTERN = re.compile(r"(?<![\d,])\d[\d,]*\.\d+")
_COMPOUND_UNIT_PATTERN = re.compile(r"\d[\d,]*\s*(?:천|백|십)(?:만|억)?")
_MULTIPLIER = {None: 1, "만": 10_000, "억": 100_000_000}


def numeric_values(text: str) -> set[int]:
    """Return unambiguous integer values represented in Korean policy text."""

    if _DECIMAL_PATTERN.search(text):
        # Decimal Korean units need place-value parsing. Extracting either side
        # of the dot as an integer can verify a materially wrong amount.
        raise UnsupportedNumberFormat("decimal values require an explicit parser rule")
    if _COMPOUND_UNIT_PATTERN.search(text):
        # Silently treating `2천만` as either 2 or 20,000,000 would let a
        # wrong benefit amount pass evidence validation.
        raise UnsupportedNumberFormat(
            "compound Korean units require an explicit parser rule"
        )

    values: set[int] = set()
    for match in _NUMBER_PATTERN.finditer(text):
        digits, unit = match.groups()
        values.add(int(digits.replace(",", "")) * _MULTIPLIER[unit])
    return values
