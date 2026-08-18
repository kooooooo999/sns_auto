import pytest
from pydantic import ValidationError

from policy_pipeline.domain.facts import (
    DerivedFactValue,
    DirectEvidenceMismatch,
    DirectFactValue,
    FactDraft,
    FactVerifier,
    FormulaInputMismatch,
    UnknownFormula,
)
from policy_pipeline.domain.source import SourceChunk


DOCUMENT_ID = "ndoc_src_001_v1"
AMOUNT_CHUNK_ID = "raw:v1:s0001"
DURATION_CHUNK_ID = "raw:v1:s0002"
AMOUNT_MENTION_ID = f"{AMOUNT_CHUNK_ID}:n0001"
DURATION_MENTION_ID = f"{DURATION_CHUNK_ID}:n0001"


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
                evidence_mention_ids=(AMOUNT_MENTION_ID,),
            ),
            "benefit.duration_months": DirectFactValue(
                value=months,
                evidence_mention_ids=(DURATION_MENTION_ID,),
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
    assert result.evidence[0].mention_ids == (AMOUNT_MENTION_ID,)


def test_unknown_formula_is_rejected_without_execution():
    draft = monthly_support_draft(formula_id="USER_PROVIDED_EXPRESSION")

    with pytest.raises(UnknownFormula):
        FactVerifier().verify(draft, matching_chunks())


def test_verification_canonicalizes_draft_field_order():
    first_draft = monthly_support_draft()
    reversed_values = dict(reversed(tuple(first_draft.values.items())))
    second_draft = first_draft.model_copy(update={"values": reversed_values})

    first = FactVerifier().verify(first_draft, matching_chunks())
    second = FactVerifier().verify(second_draft, matching_chunks())

    assert first == second
    assert [item.field for item in first.evidence] == [
        "benefit.amount_per_month",
        "benefit.duration_months",
    ]


def test_verification_canonicalizes_evidence_chunk_order():
    first_chunk_id = "raw:v1:s0100"
    second_chunk_id = "raw:v1:s0200"
    chunks = {
        first_chunk_id: make_chunk(first_chunk_id, "지원금 500000원", 0),
        second_chunk_id: make_chunk(second_chunk_id, "월 50만 원", 30),
    }
    first_draft = FactDraft(
        fact_id="fact_ordered_evidence",
        normalized_document_id=DOCUMENT_ID,
        policy_name="청년 지원",
        values={
            "benefit.amount": DirectFactValue(
                value=500_000,
                evidence_mention_ids=(
                    f"{second_chunk_id}:n0001",
                    f"{first_chunk_id}:n0001",
                ),
            )
        },
    )
    second_draft = first_draft.model_copy(
        update={
            "values": {
                "benefit.amount": DirectFactValue(
                    value=500_000,
                    evidence_mention_ids=(
                        f"{first_chunk_id}:n0001",
                        f"{second_chunk_id}:n0001",
                    ),
                )
            }
        }
    )

    first = FactVerifier().verify(first_draft, chunks)
    second = FactVerifier().verify(second_draft, chunks)

    assert first == second


def test_empty_fact_draft_is_rejected():
    with pytest.raises(ValidationError):
        FactDraft(
            fact_id="fact_empty",
            normalized_document_id=DOCUMENT_ID,
            policy_name="빈 정책",
            values={},
        )


def test_derived_value_cannot_be_used_as_formula_input():
    outer = DerivedFactValue(
        value=3_000_000,
        formula_id="MONTHLY_AMOUNT_X_MONTHS_V1",
        inputs=("benefit.amount_per_month", "benefit.duration_months"),
    )
    inner = DerivedFactValue(
        value=500_000,
        formula_id="MONTHLY_AMOUNT_X_MONTHS_V1",
        inputs=("benefit.amount_per_month", "benefit.duration_months"),
    )
    duration = DirectFactValue(
        value=6,
        evidence_mention_ids=(DURATION_MENTION_ID,),
    )

    with pytest.raises(FormulaInputMismatch):
        FactVerifier._verify_derived(
            "benefit.amount_max",
            outer,
            {
                "benefit.amount_per_month": inner,
                "benefit.duration_months": duration,
            },
        )


def test_year_mention_cannot_verify_a_duration_field():
    chunk = make_chunk(AMOUNT_CHUNK_ID, "# 2026년 청년 지원 사업")
    draft = FactDraft(
        fact_id="fact_wrong_dimension",
        normalized_document_id=DOCUMENT_ID,
        policy_name="청년 지원",
        values={
            "benefit.duration_months": DirectFactValue(
                value=2026,
                evidence_mention_ids=(AMOUNT_MENTION_ID,),
            )
        },
    )

    with pytest.raises(DirectEvidenceMismatch):
        FactVerifier().verify(draft, {chunk.chunk_id: chunk})


def test_total_currency_mention_cannot_verify_monthly_amount():
    chunk = make_chunk(AMOUNT_CHUNK_ID, "월 50만 원, 총 300만 원")
    draft = FactDraft(
        fact_id="fact_wrong_amount_role",
        normalized_document_id=DOCUMENT_ID,
        policy_name="청년 지원",
        values={
            "benefit.amount_per_month": DirectFactValue(
                value=3_000_000,
                evidence_mention_ids=(f"{AMOUNT_CHUNK_ID}:n0002",),
            )
        },
    )

    with pytest.raises(DirectEvidenceMismatch):
        FactVerifier().verify(draft, {chunk.chunk_id: chunk})
