import asyncio
from typing import Any

from fastmcp import Client

# from fastmcp.exceptions import ToolError

client = Client("http://127.0.0.1:8000/mcp")


async def get_tools_from_server() -> Any:
    async with client:
        tools = await client.list_tools()

        # printing tools
        for tool in tools:
            print(tool.name)  # noqa: T201

    return tools


async def create_task_using_mcp() -> Any:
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

    return result.data


async def update_task_status_from_mcp(task_id: str, status: str = "in_progress") -> Any:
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
    async with client:
        result = await client.call_tool("list_tasks")

        print("these are all the tasks:")  # noqa: T201
        print(result.data)  # noqa: T201

    return result.data


async def main() -> None:
    await get_tools_from_server()
    await list_tasks_using_mcp()
    task = await create_task_using_mcp()
    await list_tasks_using_mcp()
    # Update the task that was just created, using the id the server generated for it.
    await update_task_status_from_mcp(task["task_id"], "in_progress")
    await list_tasks_using_mcp()


if __name__ == "__main__":
    asyncio.run(main())
