"""Run the schema migrations shipped with the installed package."""

from __future__ import annotations

from importlib.resources import as_file, files
from pathlib import Path

from alembic import command
from alembic.config import Config


def upgrade_database(database: Path) -> None:
    """Upgrade one SQLite file without depending on the process working directory."""

    database = database.resolve()
    migration_resources = files("policy_pipeline.migrations")
    with as_file(migration_resources) as migration_directory:
        config = Config(str(migration_directory / "alembic.ini"))
        config.set_main_option(
            "script_location",
            _config_value(str(migration_directory)),
        )
        config.set_main_option(
            "sqlalchemy.url",
            _config_value(f"sqlite:///{database.as_posix()}"),
        )
        database.parent.mkdir(parents=True, exist_ok=True)
        command.upgrade(config, "head")


def _config_value(value: str) -> str:
    # Alembic stores options in an interpolating ConfigParser. Doubling a
    # percent sign preserves the literal path when the option is read back.
    return value.replace("%", "%%")


__all__ = ["upgrade_database"]
