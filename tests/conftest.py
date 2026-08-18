from __future__ import annotations

import pytest

from policy_pipeline.db import create_engine_with_pragmas, session_factory
from policy_pipeline.storage.models import Base


@pytest.fixture
def db_session(tmp_path):
    engine = create_engine_with_pragmas(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    session = session_factory(engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
