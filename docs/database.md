# Database

How tasks are stored, where the file lives, and how to look inside it, back it up and reset it.
The code is [`database.py`](../src/taskpilot_mcp/database.py).

## Contents

- [Overview](#overview)
- [Schema](#schema)
- [Where the file lives](#where-the-file-lives)
- [Python API](#python-api)
- [Behaviour you can rely on](#behaviour-you-can-rely-on)
- [Inspecting the data](#inspecting-the-data)
- [Backup and restore](#backup-and-restore)
- [Reset](#reset)
- [Moving or sharing the data](#moving-or-sharing-the-data)
- [Limits](#limits)

## Overview

Tasks live in one **SQLite** file, `tasks.db`, accessed with Python's standard-library `sqlite3`.
There is no database server and no extra dependency. Only the MCP server writes to it in normal
use; clients go through the tools.

## Schema

![Entity-relationship diagram: Schema](images/database-schema.png)

The exact statement the server runs (idempotent):

```sql
CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'todo'
)
```

| Column | Meaning | Who sets it |
| --- | --- | --- |
| `task_id` | Primary key; a random UUID such as `903f8f6b-4ed5-4ffa-903c-75ab880d3d42` | `create_task`, never the caller |
| `title` | Short name | the caller |
| `description` | Longer text, may be empty | the caller |
| `priority` | Free-form label, default `medium` | the caller |
| `status` | `todo`, `in_progress` or `done` | `todo` on creation; `update_task_status` afterwards |

The **database layer does not check that `status` is one of the three values**; it stores what it
is given. The restriction is enforced where tasks come in, by the MCP tool's schema. Rows written
by other means (for example by hand with the `sqlite3` shell) may therefore hold other values. The
chat shows such a status without a colour instead of failing.

## Where the file lives

![Flowchart: Where the file lives](images/database-where-the-file-lives.png)

| Situation | Data directory |
| --- | --- |
| `TASKPILOT_DATA_DIR=/srv/tasks` | `/srv/tasks` |
| `TASKPILOT_DATA_DIR=~/tasks` | `~/tasks`, expanded |
| `TASKPILOT_DATA_DIR=tasks` | `<current directory>/tasks` |
| Variable unset, running from a clone | `<clone>/data` |
| Variable unset, package installed with pip or uv | `./data` relative to where you start the process |
| Docker image | `/data`, a volume ([Docker](docker.md)) |

Two things to remember:

1. **It is decided once**, when `taskpilot_mcp.database` is first imported. Restart a running
   process after changing the variable.
2. **Server and chat can differ.** They are separate processes with their own environment. Only the
   server uses the database file; the chat uses the directory for its `chat_history` file. If you
   set the variable for one, set it for the other if you want them together.

The `data/` folder and `*.db` files are git-ignored, so the database is never committed.

## Python API

Call `init_db()` once before the others; the MCP server does it for you on start-up.

| Function | What it does | Returns | Raises |
| --- | --- | --- | --- |
| `resolve_data_dir(environ=None)` | Works out the data directory (see above). `environ` lets tests pass a fake environment | `Path` | |
| `init_db()` | Creates the data directory and the table if missing; safe to repeat | `None` | |
| `save_task(task)` | Inserts one task; `task` needs `task_id`, `title`, `description`, `priority`, `status` | `None` | `sqlite3.IntegrityError` for a duplicate `task_id`; `KeyError` for a missing key |
| `get_all_tasks()` | Every task as a dictionary keyed by column name | `list[dict[str, str]]` | |
| `update_task_status_in_db(task_id, status)` | Sets the status and reads the row back | the updated dict, or `{"error": "the task_id ... does not exist"}` | |

Module-level names `data_dir` and `db_path` hold the resolved locations. The tests point both at a
temporary directory, which is how they never touch your real data.

## Behaviour you can rely on

- **No leaked connections.** Every function opens its own connection and closes it in a `finally`
  block, even after an error.
- **No SQL injection.** Values are bound as parameters (`?`), never formatted into the SQL text.
- **Atomic writes.** Each change is committed before the function returns.
- **`init_db()` never destroys data.** It only creates what is missing.
- **An unknown id is reported, not raised** by `update_task_status_in_db`, so callers (and models)
  get a readable result.

## Inspecting the data

With the SQLite command-line shell (`sqlite3`), if you have it:

```bash
sqlite3 -header -column data/tasks.db "SELECT task_id, title, priority, status FROM tasks;"
```

Without it, use Python (the data directory is the default one here):

```bash
uv run python -c "import sqlite3; c = sqlite3.connect('data/tasks.db'); [print(r) for r in c.execute('SELECT * FROM tasks')]"
```

From the chat, `/tasks` shows the same rows as a table, without calling the model.

Reading the file while the server runs is safe. Avoid *writing* to it by hand while the server is
running.

## Backup and restore

The database is a single file, so a backup is a copy. For a consistent copy:

```bash
# With the sqlite3 shell: safe even while the server runs
sqlite3 data/tasks.db ".backup 'tasks-backup.db'"

# Or stop the server (Ctrl+C) and copy the file
cp data/tasks.db tasks-backup.db
```

To restore, stop the server, copy the backup over `data/tasks.db`, and start the server again.

## Reset

To start from an empty task list, stop the server and delete the file:

```bash
rm data/tasks.db        # PowerShell: Remove-Item data\tasks.db
```

The next start creates a fresh, empty table. **This cannot be undone**; back up first if the tasks
matter. To clear only the chat's typed-line history, delete `data/chat_history`.

## Moving or sharing the data

Point `TASKPILOT_DATA_DIR` at the folder you want, or copy `tasks.db` there. Because it is a plain
SQLite file, any SQLite tool can open it. Do not point two servers at one file on a network share;
SQLite is designed for local disks.

## Limits

- Built for a personal task list, not for many simultaneous writers. SQLite serialises writers, so
  concurrent writes queue up, which is fine at this scale.
- There is no migration system. Version 0.2.0 has one table; a future change to the schema will
  need a documented migration step. See [Limitations and roadmap](limitations-and-roadmap.md).
- There is no delete operation and no soft-delete. Use the reset above, or SQL by hand.
