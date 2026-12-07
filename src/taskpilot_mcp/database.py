import sqlite3
from pathlib import Path

project_root = Path(__file__).resolve().parents[2]
data_dir = project_root / "data"
db_path = data_dir / "tasks.db"


def init_db() -> None:

    data_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)

    try:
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

    conn = sqlite3.connect(db_path)

    try:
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

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    cur = conn.cursor()
    try:
        cur.execute("SELECT * FROM tasks;")
        rows = cur.fetchall()
    finally:
        conn.close()

    return [dict(row) for row in rows]


def update_task_status_in_db(task_id: str, status: str) -> dict[str, str]:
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
