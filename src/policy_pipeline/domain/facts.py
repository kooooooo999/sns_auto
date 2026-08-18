from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from policy_pipeline.domain.direct_evidence import (
    DirectEvidenceMismatch,
    FactVerificationError,
    MissingEvidenceChunk,
    MissingEvidenceMention,
    UnsupportedDirectField,
    verify_direct_evidence,
)
from policy_pipeline.domain.source import SourceChunk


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
    evidence_mention_ids: tuple[str, ...] = Field(min_length=1)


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
    mention_ids: tuple[str, ...]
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
                selected = verify_direct_evidence(
                    draft.normalized_document_id,
                    field,
                    fact_value.value,
                    fact_value.evidence_mention_ids,
                    chunks,
                )
                normalized_value = fact_value.model_copy(
                    update={
                        "evidence_mention_ids": tuple(
                            mention.mention_id for mention, _ in selected
                        )
                    }
                )
                verified_values[field] = normalized_value
                evidence.append(
                    EvidenceRef(
                        field=field,
                        normalized_document_id=draft.normalized_document_id,
                        mention_ids=normalized_value.evidence_mention_ids,
                        chunk_ids=tuple(chunk.chunk_id for _, chunk in selected),
                        quotes=tuple(chunk.text for _, chunk in selected),
                        offsets=tuple(
                            (mention.start_offset, mention.end_offset)
                            for mention, _ in selected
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
