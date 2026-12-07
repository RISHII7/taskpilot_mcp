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


async def update_task_status_from_mcp() -> Any:
    async with client:
        print("testing update normally")  # noqa: T201
        result = await client.call_tool(
            "update_task_status",
            {"task_id": "30a1197d-25ba-4d47-9325-d7c91e475d2e", "status": "in_progress"},
        )
        print(result.data)  # noqa: T201

    return result.data


async def list_tasks_using_mcp() -> Any:
    async with client:
        result = await client.call_tool("list_tasks")

        print("these are all the tasks:")  # noqa: T201
        print(result.data)  # noqa: T201

    return result.data


if __name__ == "__main__":
    asyncio.run(get_tools_from_server())
    asyncio.run(list_tasks_using_mcp())
    asyncio.run(create_task_using_mcp())
    asyncio.run(list_tasks_using_mcp())
    asyncio.run(update_task_status_from_mcp())
    asyncio.run(list_tasks_using_mcp())
