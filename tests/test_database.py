"""Tests for the SQLite persistence layer.

Every test redirects the module at a temporary database, so the real
``data/tasks.db`` is never read or modified.
"""

import sqlite3
from pathlib import Path

import pytest

from taskpilot_mcp import database


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the module at an empty temporary database and return its path."""
    data_dir = tmp_path / "data"
    db_path = data_dir / "tasks.db"
    monkeypatch.setattr(database, "data_dir", data_dir)
    monkeypatch.setattr(database, "db_path", db_path)
    return db_path


def _task(task_id: str = "1", **overrides: str) -> dict[str, str]:
    task = {
        "task_id": task_id,
        "title": f"Task {task_id}",
        "description": f"Description {task_id}",
        "priority": "medium",
        "status": "todo",
    }
    task.update(overrides)
    return task


def test_init_db_creates_directory_and_table(db: Path) -> None:
    assert not db.parent.exists()

    database.init_db()

    assert db.exists()
    with sqlite3.connect(db) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(tasks)")]
    conn.close()
    assert columns == ["task_id", "title", "description", "priority", "status"]


def test_init_db_is_idempotent_and_keeps_data(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    database.init_db()

    assert database.get_all_tasks() == [_task("1")]


def test_get_all_tasks_is_empty_for_a_new_database(db: Path) -> None:
    database.init_db()

    assert database.get_all_tasks() == []


def test_save_task_round_trips(db: Path) -> None:
    database.init_db()

    database.save_task(_task("1", priority="high", status="progress"))

    assert database.get_all_tasks() == [_task("1", priority="high", status="progress")]


def test_save_task_preserves_all_saved_tasks(db: Path) -> None:
    database.init_db()

    database.save_task(_task("1"))
    database.save_task(_task("2"))
    database.save_task(_task("3"))

    assert {t["task_id"] for t in database.get_all_tasks()} == {"1", "2", "3"}


def test_save_task_rejects_a_duplicate_id(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    with pytest.raises(sqlite3.IntegrityError):
        database.save_task(_task("1", title="Another"))

    assert database.get_all_tasks() == [_task("1")]


def test_save_task_requires_every_field(db: Path) -> None:
    database.init_db()
    incomplete = _task("1")
    del incomplete["priority"]

    with pytest.raises(KeyError):
        database.save_task(incomplete)

    assert database.get_all_tasks() == []


def test_update_task_status_returns_the_updated_record(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    updated = database.update_task_status_in_db(task_id="1", status="done")

    assert updated == _task("1", status="done")
    assert database.get_all_tasks() == [_task("1", status="done")]


def test_update_task_status_only_touches_the_requested_task(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))
    database.save_task(_task("2"))

    database.update_task_status_in_db(task_id="2", status="done")

    by_id = {t["task_id"]: t for t in database.get_all_tasks()}
    assert by_id["1"]["status"] == "todo"
    assert by_id["2"]["status"] == "done"


def test_update_task_status_reports_an_unknown_id(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    result = database.update_task_status_in_db(task_id="404", status="done")

    assert result == {"error": "the task_id 404 does not exist"}
    assert database.get_all_tasks() == [_task("1")]


def test_connections_are_closed_even_when_the_query_fails(db: Path) -> None:
    """A failing statement must not leak the connection (db file stays deletable)."""
    # No init_db(): the table does not exist, so the INSERT fails.
    db.parent.mkdir(parents=True)

    with pytest.raises(sqlite3.OperationalError):
        database.save_task(_task("1"))

    db.unlink()  # raises PermissionError on Windows if the connection leaked
    assert not db.exists()
