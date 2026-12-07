"""TaskPilot MCP server.

Publishes three task tools over MCP, backed by the SQLite layer in :mod:`taskpilot_mcp.database`:

* ``create_task``: store a new task.
* ``list_tasks``: return every stored task.
* ``update_task_status``: change the status of one task.

Run it with ``taskpilot-mcp serve`` (or ``uv run python src/taskpilot_mcp/server.py``); it serves
streamable HTTP at ``http://127.0.0.1:8000/mcp`` unless ``TASKPILOT_HOST`` or ``TASKPILOT_PORT``
say otherwise (see :mod:`taskpilot_mcp.config`). The tool list is read once at start-up, so
restart the server after adding or renaming a tool.

On start-up the server creates the ``data/`` directory and the ``tasks`` table if they are
missing, so a fresh checkout works without any manual set-up.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal
from uuid import uuid4

from fastmcp import FastMCP

from taskpilot_mcp import config
from taskpilot_mcp.database import get_all_tasks, init_db, save_task, update_task_status_in_db


@asynccontextmanager
async def lifespan(_server: FastMCP[Any]) -> AsyncIterator[None]:
    """Prepare the storage before the server accepts its first request.

    FastMCP runs this once when the server starts. ``init_db()`` is idempotent
    (``CREATE TABLE IF NOT EXISTS``), so it is also safe when the database already holds tasks:
    nothing is changed or deleted.
    """
    init_db()
    yield


# Passing the lifespan here (rather than calling init_db() under ``__main__``) covers every way
# of starting the server, including ``fastmcp run``.
mcp = FastMCP("MCP SERVER ACL", lifespan=lifespan)


@mcp.tool(name="create_task", description="this tool is created to create new tasks")
def create_task(title: str, priority: str = "medium", description: str = "") -> dict[str, str]:
    """Create a new task in the database and return it.

    Args:
        title: Short name of the task.
        priority: Free-form priority label; defaults to ``"medium"``.
        description: Longer explanation of the task; defaults to empty.

    Returns:
        The stored task, including its generated ``task_id`` (callers need it to update the task).
    """
    # A random UUID makes ids unique without having to coordinate with the database.
    task_id = str(uuid4())
    # Every new task starts as "todo", one of the values update_task_status accepts.
    status = "todo"

    task = {
        "task_id": task_id,
        "title": title,
        "description": description,
        "priority": priority,
        "status": status,
    }

    save_task(task)
    return task


@mcp.tool(
    name="list_tasks",
    description="this tool provide all the list of tasks that exists in our database",
)
def list_tasks() -> list[dict[str, str]]:
    """Return all the tasks present in the database."""
    return get_all_tasks()


@mcp.tool(
    name="update_task_status",
    description="This tool will update a specific task status based on its ID",
)
def update_task_status(
    task_id: str, status: Literal["todo", "in_progress", "done"]
) -> dict[str, str]:
    """Update the status of one task, identified by its ID.

    Args:
        task_id: Id returned by ``create_task`` or ``list_tasks``.
        status: New status. The ``Literal`` type becomes an enum in the tool's schema, so MCP
            rejects any other value before this function runs.

    Returns:
        The updated task, or ``{"error": "..."}`` if no task has this id.
    """
    return update_task_status_in_db(task_id, status)


def run(host: str | None = None, port: int | None = None) -> None:
    """Serve the tools over streamable HTTP until the process is stopped.

    Args:
        host: Interface to listen on; defaults to :func:`taskpilot_mcp.config.resolve_host`.
        port: Port to listen on; defaults to :func:`taskpilot_mcp.config.resolve_port`.

    The defaults come from the environment (``http://127.0.0.1:8000/mcp`` when nothing is set),
    and the clients read the same variables, so both sides stay in step.
    """
    mcp.run(
        transport="http",
        host=config.resolve_host() if host is None else host,
        port=config.resolve_port() if port is None else port,
    )


if __name__ == "__main__":
    run()
