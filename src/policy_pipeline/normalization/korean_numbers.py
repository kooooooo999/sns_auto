from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from policy_pipeline.domain.source import SourceChunk


class UnsupportedNumberFormat(ValueError):
    """The text needs a number parser rule instead of a best-effort guess."""


_DIGIT_TOKEN_PATTERN = re.compile(r"(?<![\d,])\d[\d,]*(?![\d,])")
_GROUPED_DIGITS_PATTERN = re.compile(r"\d{1,3}(?:,\d{3})+")
_DECIMAL_PATTERN = re.compile(r"(?<![\d,])\d[\d,]*\.\d+")
_COMPOUND_UNIT_PATTERN = re.compile(r"\d[\d,]*\s*(?:천|백|십)(?:만|억)?")
_SUFFIX_PATTERN = re.compile(
    r"(?:[ \t]*(?P<scale>억|만)(?:[ \t]*(?P<currency>원))?"
    r"|[ \t]*(?P<unit>원|개월|세|%|년))"
)
_MULTIPLIER = {None: 1, "만": 10_000, "억": 100_000_000}
NumberDimension = Literal["plain", "currency", "months", "age", "percent", "year"]
_UNIT_DIMENSIONS: dict[str, NumberDimension] = {
    "원": "currency",
    "개월": "months",
    "세": "age",
    "%": "percent",
    "년": "year",
}


class NumberMention(BaseModel):
    """One system-located numeric claim inside a persisted source chunk."""

    model_config = ConfigDict(frozen=True)

    mention_id: str
    chunk_id: str
    value: int
    dimension: NumberDimension
    raw_text: str
    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class _ParsedNumber:
    value: int
    dimension: NumberDimension
    raw_text: str
    start_offset: int
    end_offset: int


def numeric_values(text: str) -> set[int]:
    """Return unambiguous integer values represented in Korean policy text."""

    return {number.value for number in _parsed_numbers(text)}


def number_mentions(chunk: SourceChunk) -> tuple[NumberMention, ...]:
    """Give each parsed number a stable ID and document-global offsets."""

    return tuple(
        NumberMention(
            mention_id=f"{chunk.chunk_id}:n{index:04d}",
            chunk_id=chunk.chunk_id,
            value=number.value,
            dimension=number.dimension,
            raw_text=number.raw_text,
            start_offset=chunk.start_offset + number.start_offset,
            end_offset=chunk.start_offset + number.end_offset,
        )
        for index, number in enumerate(_parsed_numbers(chunk.text), start=1)
    )


def _parsed_numbers(text: str) -> tuple[_ParsedNumber, ...]:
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
    for token_match in _DIGIT_TOKEN_PATTERN.finditer(text):
        token = token_match.group()
        if "," in token and _GROUPED_DIGITS_PATTERN.fullmatch(token) is None:
            raise UnsupportedNumberFormat("comma groups must contain three digits")

    numbers: list[_ParsedNumber] = []
    for token_match in _DIGIT_TOKEN_PATTERN.finditer(text):
        suffix_match = _SUFFIX_PATTERN.match(text, token_match.end())
        scale = suffix_match.group("scale") if suffix_match else None
        currency = suffix_match.group("currency") if suffix_match else None
        unit = suffix_match.group("unit") if suffix_match else None
        end_offset = suffix_match.end() if suffix_match else token_match.end()
        dimension = "currency" if currency else _UNIT_DIMENSIONS.get(unit, "plain")
        numbers.append(
            _ParsedNumber(
                value=int(token_match.group().replace(",", ""))
                * _MULTIPLIER[scale],
                dimension=dimension,
                raw_text=text[token_match.start() : end_offset],
                start_offset=token_match.start(),
                end_offset=end_offset,
            )
        )
    return tuple(numbers)
