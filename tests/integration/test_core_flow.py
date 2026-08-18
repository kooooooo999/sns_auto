from datetime import datetime
from zoneinfo import ZoneInfo

from policy_pipeline.application.commands.ingest_source import (
    IngestSource,
    IngestSourceHandler,
)
from policy_pipeline.application.commands.verify_fact import VerifyFact, VerifyFactHandler
from policy_pipeline.application.queries.get_fact import GetFactHandler
from policy_pipeline.domain.facts import (
    DerivedFactValue,
    DirectFactValue,
    FactDraft,
    FactVerifier,
)
from policy_pipeline.domain.source import SourceSnapshot
from policy_pipeline.normalization.chunker import PolicyChunker
from policy_pipeline.storage.fact_reader import FactReader
from policy_pipeline.storage.fact_writer import FactWriter
from policy_pipeline.storage.source_reader import SourceReader
from policy_pipeline.storage.source_writer import SourceWriter


SEOUL = ZoneInfo("Asia/Seoul")


def test_ingest_verify_and_read_fact(db_session):
    snapshot = SourceSnapshot(
        source_id="src_flow_001",
        url="https://example.go.kr/policy/flow",
        publisher="기관명",
        source_type="official",
        body_text=(
            "지원금은 월 50만 원이다.\n"
            "지원 기간은 최대 6개월이다."
        ),
        content_hash="sha256:flow001",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )
    ingested = IngestSourceHandler(
        SourceWriter(db_session),
        PolicyChunker(),
    ).handle(IngestSource(snapshot=snapshot))
    draft = FactDraft(
        fact_id="fact_flow_001",
        normalized_document_id=ingested.normalized_document_id,
        policy_name="청년 지원",
        values={
            "benefit.amount_per_month": DirectFactValue(
                value=500_000,
                evidence_mention_ids=(f"{ingested.chunk_ids[0]}:n0001",),
            ),
            "benefit.duration_months": DirectFactValue(
                value=6,
                evidence_mention_ids=(f"{ingested.chunk_ids[1]}:n0001",),
            ),
            "benefit.amount_max": DerivedFactValue(
                value=3_000_000,
                formula_id="MONTHLY_AMOUNT_X_MONTHS_V1",
                inputs=(
                    "benefit.amount_per_month",
                    "benefit.duration_months",
                ),
            ),
        },
    )
    verified = VerifyFactHandler(
        SourceReader(db_session),
        FactVerifier(),
        FactWriter(db_session),
    ).handle(VerifyFact(draft=draft))
    db_session.commit()

    loaded = GetFactHandler(FactReader(db_session)).handle(verified.fact_id)

    assert loaded == verified
    assert loaded is not None
    assert loaded.values["benefit.amount_max"].origin == "derived"
