from sqlalchemy import inspect

from policy_pipeline.db import create_engine_with_pragmas
from policy_pipeline.migrations import upgrade_database


def test_sqlite_connections_enable_wal_and_foreign_keys(tmp_path):
    database_path = tmp_path / "core.db"
    engine = create_engine_with_pragmas(f"sqlite:///{database_path}")

    with engine.connect() as connection:
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()

    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1


def test_initial_migration_creates_source_tables_from_any_cwd(tmp_path, monkeypatch):
    database_path = tmp_path / "migrated.db"
    unrelated_cwd = tmp_path / "unrelated"
    unrelated_cwd.mkdir()
    monkeypatch.chdir(unrelated_cwd)

    upgrade_database(database_path)

    engine = create_engine_with_pragmas(f"sqlite:///{database_path}")
    assert {
        "source_record",
        "normalized_document",
        "source_chunk",
        "verified_fact",
    }.issubset(inspect(engine).get_table_names())
