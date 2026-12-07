"""Shared fixtures.

Every test that touches storage runs against a temporary database, so the real
``data/tasks.db`` is never read or modified.
"""

from pathlib import Path

import pytest

from taskpilot_mcp import database


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the database module at an empty temporary path and return the file path.

    Nothing is created yet: neither the ``data/`` directory nor the ``tasks`` table exists
    until the test (or :func:`task_db`) calls :func:`taskpilot_mcp.database.init_db`.
    """
    data_dir = tmp_path / "data"
    db_path = data_dir / "tasks.db"
    monkeypatch.setattr(database, "data_dir", data_dir)
    monkeypatch.setattr(database, "db_path", db_path)
    return db_path


@pytest.fixture
def task_db(db: Path) -> Path:
    """Like :func:`db`, but with the ``tasks`` table already created and empty."""
    database.init_db()
    return db
