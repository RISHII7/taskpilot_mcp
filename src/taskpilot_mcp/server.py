"""TaskPilot MCP server.

Publishes three task tools over MCP, backed by the SQLite layer in :mod:`taskpilot_mcp.database`:

* ``create_task``: store a new task.
* ``list_tasks``: return every stored task.
* ``update_task_status``: change the status of one task.

Run it with ``uv run python src/taskpilot_mcp/server.py``; it serves streamable HTTP at
``http://127.0.0.1:8000/mcp``. The tool list is read once at start-up, so restart the server
after adding or renaming a tool.
"""

from typing import Literal
from uuid import uuid4

from fastmcp import FastMCP

from taskpilot_mcp.database import get_all_tasks, save_task, update_task_status_in_db

mcp = FastMCP("MCP SERVER ACL")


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


if __name__ == "__main__":
    # Streamable HTTP transport; clients connect to http://127.0.0.1:8000/mcp.
    mcp.run(transport="http", port=8000)
