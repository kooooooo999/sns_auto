from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from policy_pipeline.domain.source import SourceChunk
from policy_pipeline.normalization.korean_numbers import (
    NumberDimension,
    NumberMention,
    UnsupportedNumberFormat,
    number_mentions,
)


class FactVerificationError(ValueError):
    """A fact draft cannot be promoted to verified state."""


class DirectEvidenceMismatch(FactVerificationError):
    pass


class MissingEvidenceChunk(FactVerificationError):
    pass


class MissingEvidenceMention(FactVerificationError):
    pass


class UnsupportedDirectField(FactVerificationError):
    pass


@dataclass(frozen=True)
class DirectFieldScope:
    dimension: NumberDimension
    nearby_keywords: tuple[str, ...] = ()


DIRECT_FIELD_SCOPES = {
    "benefit.amount": DirectFieldScope("currency"),
    "benefit.amount_per_month": DirectFieldScope(
        "currency",
        nearby_keywords=("월", "매월"),
    ),
    "benefit.duration_months": DirectFieldScope("months"),
}


def verify_direct_evidence(
    document_id: str,
    field: str,
    expected_value: int,
    mention_ids: tuple[str, ...],
    chunks: Mapping[str, SourceChunk],
) -> tuple[tuple[NumberMention, SourceChunk], ...]:
    """Resolve exact mentions and enforce the registered field scope."""

    scope = DIRECT_FIELD_SCOPES.get(field)
    if scope is None:
        raise UnsupportedDirectField(field)

    selected: list[tuple[NumberMention, SourceChunk]] = []
    for mention_id in mention_ids:
        chunk_id = mention_id.rsplit(":n", maxsplit=1)[0]
        chunk = chunks.get(chunk_id)
        if chunk is None or chunk.normalized_document_id != document_id:
            raise MissingEvidenceChunk(f"{field}: missing evidence chunk {chunk_id}")
        try:
            mention_index = {
                mention.mention_id: mention for mention in number_mentions(chunk)
            }
        except UnsupportedNumberFormat as error:
            raise DirectEvidenceMismatch(f"{field}: {error}") from error
        mention = mention_index.get(mention_id)
        if mention is None:
            raise MissingEvidenceMention(
                f"{field}: missing evidence mention {mention_id}"
            )
        if not _matches_scope(mention, chunk, expected_value, scope):
            raise DirectEvidenceMismatch(
                f"{field}: mention must equal {expected_value} "
                f"with dimension {scope.dimension} and required context"
            )
        selected.append((mention, chunk))

    return tuple(
        sorted(selected, key=lambda item: (item[0].start_offset, item[0].mention_id))
    )


def _matches_scope(
    mention: NumberMention,
    chunk: SourceChunk,
    expected_value: int,
    scope: DirectFieldScope,
) -> bool:
    if mention.value != expected_value or mention.dimension != scope.dimension:
        return False
    if not scope.nearby_keywords:
        return True
    local_start = mention.start_offset - chunk.start_offset
    local_end = mention.end_offset - chunk.start_offset
    nearby = (
        chunk.text[max(0, local_start - 8) : local_start]
        + chunk.text[local_end : local_end + 8]
    )
    return any(keyword in nearby for keyword in scope.nearby_keywords)
