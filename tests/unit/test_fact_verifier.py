import pytest

from policy_pipeline.domain.facts import (
    DerivedFactValue,
    DirectEvidenceMismatch,
    DirectFactValue,
    FactDraft,
    FactVerifier,
    UnknownFormula,
)
from policy_pipeline.domain.source import SourceChunk


DOCUMENT_ID = "ndoc_src_001_v1"
AMOUNT_CHUNK_ID = "raw:v1:s0001"
DURATION_CHUNK_ID = "raw:v1:s0002"


def make_chunk(chunk_id: str, text: str, start_offset: int = 0) -> SourceChunk:
    return SourceChunk(
        chunk_id=chunk_id,
        normalized_document_id=DOCUMENT_ID,
        kind="sentence",
        text=text,
        start_offset=start_offset,
        end_offset=start_offset + len(text),
    )


def monthly_support_draft(
    *,
    monthly: int = 500_000,
    months: int = 6,
    total: int = 3_000_000,
    formula_id: str = "MONTHLY_AMOUNT_X_MONTHS_V1",
) -> FactDraft:
    return FactDraft(
        fact_id="fact_001",
        normalized_document_id=DOCUMENT_ID,
        policy_name="청년 지원",
        values={
            "benefit.amount_per_month": DirectFactValue(
                value=monthly,
                evidence_chunk_ids=(AMOUNT_CHUNK_ID,),
            ),
            "benefit.duration_months": DirectFactValue(
                value=months,
                evidence_chunk_ids=(DURATION_CHUNK_ID,),
            ),
            "benefit.amount_max": DerivedFactValue(
                value=total,
                formula_id=formula_id,
                inputs=(
                    "benefit.amount_per_month",
                    "benefit.duration_months",
                ),
            ),
        },
    )


def matching_chunks() -> dict[str, SourceChunk]:
    return {
        AMOUNT_CHUNK_ID: make_chunk(
            AMOUNT_CHUNK_ID,
            "지원금은 월 50만 원이다.",
        ),
        DURATION_CHUNK_ID: make_chunk(
            DURATION_CHUNK_ID,
            "지원 기간은 최대 6개월이다.",
            start_offset=20,
        ),
    }


def test_direct_value_must_exist_in_its_evidence_chunk():
    draft = monthly_support_draft(monthly=600_000)

    with pytest.raises(DirectEvidenceMismatch):
        FactVerifier().verify(draft, matching_chunks())


def test_allowlisted_formula_recomputes_derived_total():
    result = FactVerifier().verify(monthly_support_draft(), matching_chunks())

    assert result.values["benefit.amount_max"].value == 3_000_000
    assert result.verification_status == "verified"
    assert result.evidence[0].chunk_ids == (AMOUNT_CHUNK_ID,)


def test_unknown_formula_is_rejected_without_execution():
    draft = monthly_support_draft(formula_id="USER_PROVIDED_EXPRESSION")

    with pytest.raises(UnknownFormula):
        FactVerifier().verify(draft, matching_chunks())
