"""SQLite persistence layer for TaskPilot MCP.

Tasks are stored in a single ``tasks`` table inside ``<project root>/data/tasks.db``, using only
the standard-library ``sqlite3`` module. Every function opens its own short-lived connection and
always closes it in a ``finally`` block, so no connection is ever left open, even on an error.

Call :func:`init_db` once before using any other function, so the table exists.
"""

import sqlite3
from pathlib import Path

# <project root>/src/taskpilot_mcp/database.py -> parents[2] is the project root.
project_root = Path(__file__).resolve().parents[2]
# Module-level on purpose: the tests point these two names at a temporary directory.
data_dir = project_root / "data"
db_path = data_dir / "tasks.db"


def init_db() -> None:
    """Create the ``data/`` directory and the ``tasks`` table if they do not exist.

    Safe to call repeatedly: existing tables and rows are left untouched.
    """
    data_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)

    try:
        # task_id is the primary key, so saving the same id twice is rejected by SQLite.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'todo'
            )
        """)

        conn.commit()
    finally:
        conn.close()


def save_task(task: dict[str, str]) -> None:
    """Insert a new task.

    Args:
        task: A mapping with the keys ``task_id``, ``title``, ``description``, ``priority``
            and ``status``.

    Raises:
        sqlite3.IntegrityError: If a task with the same ``task_id`` already exists.
    """
    conn = sqlite3.connect(db_path)

    try:
        # Parameterised query: values are bound by sqlite3, never formatted into the SQL string.
        conn.execute(
            """
            INSERT INTO tasks (
                task_id, title, description, priority, status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                task["task_id"],
                task["title"],
                task["description"],
                task["priority"],
                task["status"],
            ),
        )

        conn.commit()
    finally:
        conn.close()


def get_all_tasks() -> list[dict[str, str]]:
    """Return every stored task, each as a plain dictionary keyed by column name."""
    conn = sqlite3.connect(db_path)
    # Row objects allow access by column name, which dict(row) below relies on.
    conn.row_factory = sqlite3.Row

    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM tasks;")
        rows = cur.fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]


def update_task_status_in_db(task_id: str, status: str) -> dict[str, str]:
    """Set the status of one task and return the updated record.

    The status value is stored as given; restricting it to the allowed values is the job of the
    caller (the MCP tool validates it with a ``Literal`` type).

    Args:
        task_id: Id of the task to update.
        status: The new status.

    Returns:
        The updated task as a dictionary, or ``{"error": "..."}`` if no task has this id. An
        unknown id is reported this way instead of raising, so MCP clients get a readable result.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            UPDATE tasks
            SET status = ?
            WHERE task_id = ?
            """,
            (status, task_id),
        )
        conn.commit()
        # Read the row back so the caller receives exactly what is stored; None means no such id.
        record = conn.execute(
            """
            SELECT * FROM tasks
            WHERE task_id = ?
            """,
            (task_id,),
        ).fetchone()

    finally:
        conn.close()
    if record is None:
        return {"error": f"the task_id {task_id} does not exist"}
    return dict(record)


if __name__ == "__main__":
    # Manual smoke run against the real database (excluded from coverage and from the tests).
    print("TEST 1: Existing task")  # noqa: T201
    print(  # noqa: T201
        update_task_status_in_db(task_id="26f5a22e-4944-470d-9cbc-06c75a5227a1", status="done")
    )

    print("TEST 2: Nonexistent task")  # noqa: T201
    print(  # noqa: T201
        update_task_status_in_db(task_id="26f5a22e-4944-470d-9cbc-06c75a5227a2", status="done")
    )
