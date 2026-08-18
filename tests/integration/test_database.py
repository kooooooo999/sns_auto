from policy_pipeline.db import create_engine_with_pragmas


def test_sqlite_connections_enable_wal_and_foreign_keys(tmp_path):
    database_path = tmp_path / "core.db"
    engine = create_engine_with_pragmas(f"sqlite:///{database_path}")

    with engine.connect() as connection:
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()

    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1
