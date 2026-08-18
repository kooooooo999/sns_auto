from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from policy_pipeline.domain.source import SourceChunk
from policy_pipeline.normalization.korean_numbers import (
    UnsupportedNumberFormat,
    numeric_values,
)


class FactVerificationError(ValueError):
    """A fact draft cannot be promoted to verified state."""


class DirectEvidenceMismatch(FactVerificationError):
    pass


class MissingEvidenceChunk(FactVerificationError):
    pass


class UnknownFormula(FactVerificationError):
    pass


class FormulaInputMismatch(FactVerificationError):
    pass


class DerivedValueMismatch(FactVerificationError):
    pass


class DirectFactValue(BaseModel):
    model_config = ConfigDict(frozen=True)

    origin: Literal["direct"] = "direct"
    value: int
    evidence_chunk_ids: tuple[str, ...] = Field(min_length=1)


class DerivedFactValue(BaseModel):
    model_config = ConfigDict(frozen=True)

    origin: Literal["derived"] = "derived"
    value: int
    formula_id: str
    inputs: tuple[str, ...] = Field(min_length=1)


FactValue = Annotated[
    DirectFactValue | DerivedFactValue,
    Field(discriminator="origin"),
]


class FactDraft(BaseModel):
    model_config = ConfigDict(frozen=True)

    fact_id: str
    normalized_document_id: str
    policy_name: str
    values: dict[str, FactValue] = Field(min_length=1)


class EvidenceRef(BaseModel):
    model_config = ConfigDict(frozen=True)

    field: str
    normalized_document_id: str
    chunk_ids: tuple[str, ...]
    quotes: tuple[str, ...]
    offsets: tuple[tuple[int, int], ...]


class VerifiedFact(BaseModel):
    model_config = ConfigDict(frozen=True)

    fact_id: str
    normalized_document_id: str
    policy_name: str
    values: dict[str, FactValue]
    evidence: tuple[EvidenceRef, ...]
    verification_status: Literal["verified"] = "verified"


@dataclass(frozen=True)
class Formula:
    required_inputs: tuple[str, ...]
    calculate: Callable[[Mapping[str, int]], int]


def _monthly_amount_times_months(values: Mapping[str, int]) -> int:
    return (
        values["benefit.amount_per_month"]
        * values["benefit.duration_months"]
    )


FORMULAS = {
    "MONTHLY_AMOUNT_X_MONTHS_V1": Formula(
        required_inputs=(
            "benefit.amount_per_month",
            "benefit.duration_months",
        ),
        calculate=_monthly_amount_times_months,
    )
}


class FactVerifier:
    """Promote a draft only when every value has reproducible evidence."""

    def verify(
        self,
        draft: FactDraft,
        chunks: Mapping[str, SourceChunk],
    ) -> VerifiedFact:
        verified_values: dict[str, FactValue] = {}
        evidence: list[EvidenceRef] = []

        ordered_values = sorted(draft.values.items())
        for field, fact_value in ordered_values:
            if isinstance(fact_value, DirectFactValue):
                selected = self._verify_direct(draft, field, fact_value, chunks)
                normalized_value = fact_value.model_copy(
                    update={
                        "evidence_chunk_ids": tuple(
                            chunk.chunk_id for chunk in selected
                        )
                    }
                )
                verified_values[field] = normalized_value
                evidence.append(
                    EvidenceRef(
                        field=field,
                        normalized_document_id=draft.normalized_document_id,
                        chunk_ids=normalized_value.evidence_chunk_ids,
                        quotes=tuple(chunk.text for chunk in selected),
                        offsets=tuple(
                            (chunk.start_offset, chunk.end_offset)
                            for chunk in selected
                        ),
                    )
                )

        for field, fact_value in ordered_values:
            if isinstance(fact_value, DerivedFactValue):
                self._verify_derived(field, fact_value, verified_values)
                verified_values[field] = fact_value

        return VerifiedFact(
            fact_id=draft.fact_id,
            normalized_document_id=draft.normalized_document_id,
            policy_name=draft.policy_name,
            values=verified_values,
            evidence=tuple(evidence),
        )

    @staticmethod
    def _verify_direct(
        draft: FactDraft,
        field: str,
        fact_value: DirectFactValue,
        chunks: Mapping[str, SourceChunk],
    ) -> tuple[SourceChunk, ...]:
        selected: list[SourceChunk] = []
        represented_values: set[int] = set()
        for chunk_id in fact_value.evidence_chunk_ids:
            chunk = chunks.get(chunk_id)
            if chunk is None or chunk.normalized_document_id != draft.normalized_document_id:
                raise MissingEvidenceChunk(f"{field}: missing evidence chunk {chunk_id}")
            selected.append(chunk)
            try:
                represented_values.update(numeric_values(chunk.text))
            except UnsupportedNumberFormat as error:
                raise DirectEvidenceMismatch(f"{field}: {error}") from error

        if fact_value.value not in represented_values:
            raise DirectEvidenceMismatch(
                f"{field}: {fact_value.value} is absent from selected evidence"
            )
        return tuple(
            sorted(selected, key=lambda chunk: (chunk.start_offset, chunk.chunk_id))
        )

    @staticmethod
    def _verify_derived(
        field: str,
        fact_value: DerivedFactValue,
        verified_values: Mapping[str, FactValue],
    ) -> None:
        formula = FORMULAS.get(fact_value.formula_id)
        if formula is None:
            raise UnknownFormula(fact_value.formula_id)
        if fact_value.inputs != formula.required_inputs:
            raise FormulaInputMismatch(f"{field}: formula inputs do not match")

        inputs: dict[str, int] = {}
        for input_name in formula.required_inputs:
            input_value = verified_values.get(input_name)
            if input_value is None:
                raise FormulaInputMismatch(f"{field}: unverified input {input_name}")
            if not isinstance(input_value, DirectFactValue):
                raise FormulaInputMismatch(
                    f"{field}: derived inputs require dependency resolution"
                )
            inputs[input_name] = input_value.value

        calculated = formula.calculate(inputs)
        if calculated != fact_value.value:
            raise DerivedValueMismatch(
                f"{field}: expected {calculated}, got {fact_value.value}"
            )
