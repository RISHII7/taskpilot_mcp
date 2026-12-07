"""Shared fixtures.

Every test that touches storage runs against a temporary database, so the real
``data/tasks.db`` is never read or modified. The terminal console is pinned to plain 80-column
output, so what a test sees does not depend on the machine (CI sets ``FORCE_COLOR``).
"""

from pathlib import Path

import pytest
from rich.console import Console

from taskpilot_mcp import database, ui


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


@pytest.fixture(autouse=True)
def plain_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the shared console print plain text, never colour codes, whatever the environment.

    It still writes to whatever ``sys.stdout`` is at the time (so ``capsys`` sees it); only the
    colour, terminal detection and width are fixed. ``force_terminal=False`` also ignores
    ``FORCE_COLOR``, and the spinner is skipped as it is on any non-terminal.
    """
    monkeypatch.setattr(ui, "console", Console(force_terminal=False, color_system=None, width=80))
