"""Tests for the SQLite persistence layer.

Every test redirects the module at a temporary database (the ``db`` fixture in ``conftest.py``),
so the real ``data/tasks.db`` is never read or modified.
"""

import sqlite3
from collections.abc import Callable
from functools import partial
from pathlib import Path

import pytest

from taskpilot_mcp import database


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


def test_module_paths_point_at_data_tasks_db_in_the_project_root() -> None:
    """Without the ``db`` fixture, the module must target <project root>/data/tasks.db."""
    assert (database.project_root / "pyproject.toml").is_file()
    assert database.data_dir == database.project_root / "data"
    assert database.db_path == database.data_dir / "tasks.db"


def test_init_db_creates_missing_parent_directories(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nested = tmp_path / "a" / "b" / "data"
    monkeypatch.setattr(database, "data_dir", nested)
    monkeypatch.setattr(database, "db_path", nested / "tasks.db")

    database.init_db()

    assert (nested / "tasks.db").is_file()


def test_init_db_defines_the_documented_schema(db: Path) -> None:
    database.init_db()

    conn = sqlite3.connect(db)
    try:
        info = {row[1]: row for row in conn.execute("PRAGMA table_info(tasks)")}
    finally:
        conn.close()

    # row = (cid, name, type, notnull, default, pk)
    assert info["task_id"][5] == 1  # primary key
    assert info["priority"][4] == "'medium'"
    assert info["status"][4] == "'todo'"
    assert all(info[name][3] == 1 for name in ("title", "description", "priority", "status"))


def test_column_defaults_apply_when_a_value_is_omitted(db: Path) -> None:
    database.init_db()
    conn = sqlite3.connect(db)
    try:
        conn.execute("INSERT INTO tasks (task_id, title, description) VALUES ('1', 't', 'd')")
        conn.commit()
    finally:
        conn.close()

    assert database.get_all_tasks() == [_task("1", title="t", description="d")]


def test_get_all_tasks_returns_plain_dictionaries_with_every_column(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    (task,) = database.get_all_tasks()

    assert type(task) is dict
    assert list(task) == ["task_id", "title", "description", "priority", "status"]


def test_get_all_tasks_returns_tasks_in_insertion_order(db: Path) -> None:
    database.init_db()
    for task_id in ("b", "c", "a"):
        database.save_task(_task(task_id))

    assert [t["task_id"] for t in database.get_all_tasks()] == ["b", "c", "a"]


def test_values_are_stored_literally_not_executed_as_sql(db: Path) -> None:
    """Parameterised queries: quotes and SQL keywords in a value are plain text."""
    database.init_db()
    hostile = "x'); DROP TABLE tasks; --"

    database.save_task(_task("1", title=hostile, description=hostile))
    database.update_task_status_in_db(task_id="1' OR '1'='1", status="done")

    assert database.get_all_tasks() == [_task("1", title=hostile, description=hostile)]


def test_unicode_and_long_text_round_trip(db: Path) -> None:
    database.init_db()
    task = _task("1", title="Tâche 任务 🚀", description="line one\nline two " + "x" * 10_000)

    database.save_task(task)

    assert database.get_all_tasks() == [task]


def test_task_ids_are_case_sensitive(db: Path) -> None:
    database.init_db()
    database.save_task(_task("abc"))
    database.save_task(_task("ABC"))

    assert len(database.get_all_tasks()) == 2


@pytest.mark.parametrize("status", ["todo", "in_progress", "done"])
def test_update_task_status_accepts_every_tool_status(db: Path, status: str) -> None:
    database.init_db()
    database.save_task(_task("1", status="todo"))

    updated = database.update_task_status_in_db(task_id="1", status=status)

    assert updated["status"] == status
    assert database.get_all_tasks() == [_task("1", status=status)]


def test_update_task_status_is_idempotent(db: Path) -> None:
    database.init_db()
    database.save_task(_task("1"))

    first = database.update_task_status_in_db(task_id="1", status="done")
    second = database.update_task_status_in_db(task_id="1", status="done")

    assert first == second == _task("1", status="done")


def test_update_task_status_does_not_validate_the_status_value(db: Path) -> None:
    """Allowed values are enforced by the MCP tool's Literal type, not by the storage layer."""
    database.init_db()
    database.save_task(_task("1"))

    updated = database.update_task_status_in_db(task_id="1", status="anything")

    assert updated["status"] == "anything"


def test_update_task_status_never_creates_a_row(db: Path) -> None:
    database.init_db()

    result = database.update_task_status_in_db(task_id="ghost", status="done")

    assert "error" in result
    assert database.get_all_tasks() == []


def test_update_task_status_reports_the_requested_id_in_the_error(db: Path) -> None:
    database.init_db()

    result = database.update_task_status_in_db(task_id="26f5a22e", status="done")

    assert result == {"error": "the task_id 26f5a22e does not exist"}


def test_reads_and_updates_fail_clearly_before_init_db(db: Path) -> None:
    """Using the module before init_db() is an error, not a silent empty result."""
    db.parent.mkdir(parents=True)

    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        database.get_all_tasks()
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        database.update_task_status_in_db(task_id="1", status="done")


@pytest.mark.parametrize(
    "call",
    [
        database.get_all_tasks,
        partial(database.update_task_status_in_db, task_id="1", status="done"),
    ],
    ids=["get_all_tasks", "update_task_status_in_db"],
)
def test_read_and_update_close_their_connection_when_the_query_fails(
    db: Path, call: Callable[[], object]
) -> None:
    db.parent.mkdir(parents=True)

    with pytest.raises(sqlite3.OperationalError):
        call()

    db.unlink()  # raises PermissionError on Windows if the connection leaked
    assert not db.exists()
