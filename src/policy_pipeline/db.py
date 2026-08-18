from __future__ import annotations

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


def create_engine_with_pragmas(database_url: str) -> Engine:
    """Create a SQLite engine with the concurrency and integrity rules enabled."""

    engine = create_engine(database_url)

    @event.listens_for(engine, "connect")
    def set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        # WAL lets local read queries continue while a command commits a write.
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return sessions that keep transaction boundaries explicit."""

    return sessionmaker(bind=engine, expire_on_commit=False)
