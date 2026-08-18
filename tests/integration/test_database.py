from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from policy_pipeline.db import create_engine_with_pragmas


def test_sqlite_connections_enable_wal_and_foreign_keys(tmp_path):
    database_path = tmp_path / "core.db"
    engine = create_engine_with_pragmas(f"sqlite:///{database_path}")

    with engine.connect() as connection:
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()

    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1


def test_initial_migration_creates_source_tables(tmp_path):
    database_path = tmp_path / "migrated.db"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path}")

    command.upgrade(config, "head")

    engine = create_engine_with_pragmas(f"sqlite:///{database_path}")
    assert {
        "source_record",
        "normalized_document",
        "source_chunk",
        "verified_fact",
    }.issubset(inspect(engine).get_table_names())
