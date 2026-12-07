"""Demo client for the TaskPilot MCP server.

Connects to the server over streamable HTTP and walks through every tool: list the tools, list
the tasks, create a task, then update *that* task's status using the id the server returned.

Start the server first (``uv run python src/taskpilot_mcp/server.py``), then run this file with
``uv run python src/taskpilot_mcp/client.py``. It connects to ``http://127.0.0.1:8000/mcp``, or to
``TASKPILOT_URL`` (or the host and port variables) when those are set. If a tool reports
``Unknown tool``, the running server is older than the code on disk: restart it.
"""

import asyncio
from typing import Any

from fastmcp import Client

from taskpilot_mcp import config

# One client object, reused by every helper below. The connection is opened and closed by the
# ``async with client`` block inside each helper, so nothing stays connected between calls.
client = Client(config.resolve_url())


async def get_tools_from_server() -> Any:
    """Print and return the tools the server publishes."""
    async with client:
        tools = await client.list_tools()

        # Printing the names is the quickest way to confirm the server has the latest tools.
        for tool in tools:
            print(tool.name)  # noqa: T201

    return tools


async def create_task_using_mcp() -> Any:
    """Create a sample task through the ``create_task`` tool.

    Returns:
        The task as stored by the server, including its generated ``task_id``.
    """
    async with client:
        result = await client.call_tool(
            "create_task",
            {
                "title": "Record MCP Tutorial",
                "priority": "high",
                "description": "Create a YouTube tutorial about MCP",
            },
        )

        print(result.data)  # noqa: T201

    # Annotated as Any: the shape of a tool result is only known at run time.
    return result.data


async def update_task_status_from_mcp(task_id: str, status: str = "in_progress") -> Any:
    """Change the status of one task through the ``update_task_status`` tool.

    Args:
        task_id: Id of an existing task, for example the one ``create_task`` returned.
        status: New status; the server accepts ``todo``, ``in_progress`` or ``done``.

    Returns:
        The updated task.

    Raises:
        RuntimeError: If the server reports that no task has this id.
    """
    async with client:
        print("testing update normally")  # noqa: T201
        result = await client.call_tool(
            "update_task_status",
            {"task_id": task_id, "status": status},
        )
        print(result.data)  # noqa: T201

    # The server reports an unknown id as {"error": ...} instead of raising; do not hide it.
    if "error" in result.data:
        raise RuntimeError(result.data["error"])

    return result.data


async def list_tasks_using_mcp() -> Any:
    """Print and return every task through the ``list_tasks`` tool."""
    async with client:
        result = await client.call_tool("list_tasks")

        print("these are all the tasks:")  # noqa: T201
        print(result.data)  # noqa: T201

    return result.data


async def main() -> None:
    """Run the whole demo in a single event loop."""
    await get_tools_from_server()
    await list_tasks_using_mcp()
    task = await create_task_using_mcp()
    await list_tasks_using_mcp()
    # Update the task that was just created, using the id the server generated for it.
    await update_task_status_from_mcp(task["task_id"], "in_progress")
    await list_tasks_using_mcp()


if __name__ == "__main__":
    asyncio.run(main())
