from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

import typer
from alembic import command as alembic_command
from alembic.config import Config

from policy_pipeline.application.commands.ingest_source import (
    IngestSource,
    IngestSourceHandler,
)
from policy_pipeline.application.commands.verify_fact import VerifyFact, VerifyFactHandler
from policy_pipeline.application.queries.get_fact import GetFactHandler
from policy_pipeline.db import create_engine_with_pragmas, session_factory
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


app = typer.Typer(add_completion=False, no_args_is_help=True)
DatabaseOption = Annotated[Path, typer.Option(help="SQLite database file")]
SEOUL = ZoneInfo("Asia/Seoul")


@app.command("init-db")
def init_db(database: DatabaseOption) -> None:
    """Create or upgrade the local SQLite schema."""

    _upgrade_database(database)
    typer.echo(json.dumps({"database": str(database), "status": "ready"}))


@app.command()
def demo(database: DatabaseOption) -> None:
    """Run one deterministic source-to-verified-fact example."""

    _upgrade_database(database)
    engine = create_engine_with_pragmas(_database_url(database))
    session = session_factory(engine)()
    try:
        ingested = IngestSourceHandler(
            SourceWriter(session),
            PolicyChunker(),
        ).handle(IngestSource(snapshot=_demo_snapshot()))
        draft = _demo_fact_draft(
            ingested.normalized_document_id,
            ingested.chunk_ids,
        )
        verified = VerifyFactHandler(
            SourceReader(session),
            FactVerifier(),
            FactWriter(session),
        ).handle(VerifyFact(draft=draft))
        session.commit()
        loaded = GetFactHandler(FactReader(session)).handle(verified.fact_id)
        if loaded is None:
            raise RuntimeError("verified fact disappeared after commit")
        typer.echo(
            json.dumps(
                {
                    "fact_id": loaded.fact_id,
                    "normalized_document_id": loaded.normalized_document_id,
                    "verification_status": loaded.verification_status,
                    "amount_max": loaded.values["benefit.amount_max"].value,
                },
                ensure_ascii=False,
            )
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()


def _upgrade_database(database: Path) -> None:
    database.parent.mkdir(parents=True, exist_ok=True)
    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    config = Config(str(config_path))
    config.set_main_option("sqlalchemy.url", _database_url(database))
    alembic_command.upgrade(config, "head")


def _database_url(database: Path) -> str:
    return f"sqlite:///{database.resolve().as_posix()}"


def _demo_snapshot() -> SourceSnapshot:
    return SourceSnapshot(
        source_id="src_demo_001",
        url="https://example.go.kr/policy/demo",
        publisher="예시 기관",
        source_type="official",
        body_text=(
            "지원금은 월 50만 원이다.\n"
            "지원 기간은 최대 6개월이다."
        ),
        content_hash="sha256:demo001",
        collected_at=datetime(2026, 8, 18, 9, 0, tzinfo=SEOUL),
    )


def _demo_fact_draft(
    normalized_document_id: str,
    chunk_ids: tuple[str, ...],
) -> FactDraft:
    return FactDraft(
        fact_id="fact_demo_001",
        normalized_document_id=normalized_document_id,
        policy_name="청년 지원 예시",
        values={
            "benefit.amount_per_month": DirectFactValue(
                value=500_000,
                evidence_chunk_ids=(chunk_ids[0],),
            ),
            "benefit.duration_months": DirectFactValue(
                value=6,
                evidence_chunk_ids=(chunk_ids[1],),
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
