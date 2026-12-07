"""Tests for the MCP server and its three task tools.

The tools are driven the way a real MCP client drives them, through FastMCP's in-memory
transport, so tool registration, argument validation, the JSON schema and the result encoding
are all exercised. Storage is a temporary database (see ``conftest.py``); no network is used.
"""

import asyncio
import sqlite3
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from taskpilot_mcp import database, server

TASK_KEYS = ["task_id", "title", "description", "priority", "status"]
STATUSES = ["todo", "in_progress", "done"]


@pytest.fixture
async def mcp_client(task_db: Path) -> AsyncIterator[Client[Any]]:
    """A connected in-memory client for the server, backed by an empty temporary database."""
    async with Client(server.mcp) as connected:
        yield connected


@pytest.fixture
def empty_data_dir(db: Path) -> Path:
    """An existing, empty ``data/`` directory with no database file or table in it."""
    db.parent.mkdir(parents=True)
    return db.parent


async def _create(client: Client[Any], **arguments: str) -> dict[str, str]:
    result = await client.call_tool("create_task", {"title": "Write tests", **arguments})
    task: dict[str, str] = result.data
    return task


async def _tool(client: Client[Any], name: str) -> Any:
    return next(tool for tool in await client.list_tools() if tool.name == name)


# --------------------------------------------------------------------------- registration


async def test_server_publishes_exactly_the_three_task_tools(mcp_client: Client[Any]) -> None:
    names = {tool.name for tool in await mcp_client.list_tools()}

    assert names == {"create_task", "list_tasks", "update_task_status"}


async def test_every_tool_has_a_description(mcp_client: Client[Any]) -> None:
    for tool in await mcp_client.list_tools():
        assert tool.description, f"{tool.name} has no description"


def test_server_has_a_name() -> None:
    assert server.mcp.name == "MCP SERVER ACL"


async def test_create_task_schema_requires_only_a_title(mcp_client: Client[Any]) -> None:
    schema = (await _tool(mcp_client, "create_task")).input_schema

    assert schema["required"] == ["title"]
    assert set(schema["properties"]) == {"title", "priority", "description"}
    assert schema["properties"]["priority"]["default"] == "medium"
    assert schema["properties"]["description"]["default"] == ""


async def test_list_tasks_schema_takes_no_arguments(mcp_client: Client[Any]) -> None:
    schema = (await _tool(mcp_client, "list_tasks")).input_schema

    assert schema["properties"] == {}
    assert "required" not in schema


async def test_update_task_status_schema_restricts_status_to_an_enum(
    mcp_client: Client[Any],
) -> None:
    schema = (await _tool(mcp_client, "update_task_status")).input_schema

    assert schema["required"] == ["task_id", "status"]
    assert schema["properties"]["status"]["enum"] == STATUSES


async def test_docstrings_describe_the_arguments_in_the_schema(mcp_client: Client[Any]) -> None:
    schema = (await _tool(mcp_client, "create_task")).input_schema

    assert schema["properties"]["title"]["description"]


# --------------------------------------------------------------------------- create_task


async def test_create_task_applies_the_defaults(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="Buy milk")

    assert list(task) == TASK_KEYS
    assert task["title"] == "Buy milk"
    assert task["priority"] == "medium"
    assert task["description"] == ""
    assert task["status"] == "todo"


async def test_create_task_keeps_the_given_values(mcp_client: Client[Any]) -> None:
    task = await _create(
        mcp_client, title="Record MCP Tutorial", priority="high", description="For YouTube"
    )

    assert task["title"] == "Record MCP Tutorial"
    assert task["priority"] == "high"
    assert task["description"] == "For YouTube"


async def test_create_task_generates_a_valid_uuid(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client)

    assert str(UUID(task["task_id"])) == task["task_id"]


async def test_create_task_generates_a_new_id_every_time(mcp_client: Client[Any]) -> None:
    ids = {(await _create(mcp_client))["task_id"] for _ in range(5)}

    assert len(ids) == 5


async def test_create_task_always_starts_as_todo(mcp_client: Client[Any]) -> None:
    """New tasks use the same spelling update_task_status accepts, so they can be reset."""
    task = await _create(mcp_client, priority="urgent")

    assert task["status"] == "todo"
    assert task["status"] in STATUSES


async def test_create_task_stores_the_task_in_the_database(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="Persist me")

    assert database.get_all_tasks() == [task]


async def test_create_task_accepts_unicode_text(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="Tâche 任务 🚀", description="ligne un\nligne deux")

    assert database.get_all_tasks() == [task]


async def test_create_task_treats_sql_in_a_title_as_text(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="x'); DROP TABLE tasks; --")

    assert database.get_all_tasks() == [task]


async def test_create_task_requires_a_title(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError, match="title"):
        await mcp_client.call_tool("create_task", {})

    assert database.get_all_tasks() == []


async def test_create_task_rejects_a_non_text_title(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError):
        await mcp_client.call_tool("create_task", {"title": ["not", "text"]})

    assert database.get_all_tasks() == []


async def test_create_task_rejects_unknown_arguments(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError):
        await mcp_client.call_tool("create_task", {"title": "x", "colour": "red"})

    assert database.get_all_tasks() == []


# ---------------------------------------------------------------------------- list_tasks


async def test_list_tasks_is_empty_for_a_new_database(mcp_client: Client[Any]) -> None:
    result = await mcp_client.call_tool("list_tasks")

    assert result.data == []


async def test_list_tasks_returns_every_created_task(mcp_client: Client[Any]) -> None:
    first = await _create(mcp_client, title="First")
    second = await _create(mcp_client, title="Second")

    result = await mcp_client.call_tool("list_tasks")

    assert result.data == [first, second]


async def test_list_tasks_returns_dictionaries_with_every_column(mcp_client: Client[Any]) -> None:
    await _create(mcp_client)

    result = await mcp_client.call_tool("list_tasks")

    assert all(list(task) == TASK_KEYS for task in result.data)


async def test_list_tasks_sees_tasks_saved_outside_the_server(mcp_client: Client[Any]) -> None:
    """Every call reads the database again, so nothing is cached between calls."""
    external = {
        "task_id": "external-1",
        "title": "From another process",
        "description": "",
        "priority": "low",
        "status": "done",
    }
    database.save_task(external)

    result = await mcp_client.call_tool("list_tasks")

    assert result.data == [external]


async def test_list_tasks_rejects_arguments(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError):
        await mcp_client.call_tool("list_tasks", {"status": "done"})


# ---------------------------------------------------------------------- update_task_status


@pytest.mark.parametrize("status", STATUSES)
async def test_update_task_status_accepts_every_allowed_status(
    mcp_client: Client[Any], status: str
) -> None:
    task = await _create(mcp_client)

    result = await mcp_client.call_tool(
        "update_task_status", {"task_id": task["task_id"], "status": status}
    )

    assert result.data == {**task, "status": status}
    assert database.get_all_tasks() == [{**task, "status": status}]


async def test_update_task_status_can_return_a_task_to_todo(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client)
    await mcp_client.call_tool("update_task_status", {"task_id": task["task_id"], "status": "done"})

    result = await mcp_client.call_tool(
        "update_task_status", {"task_id": task["task_id"], "status": "todo"}
    )

    assert result.data["status"] == "todo"


async def test_update_task_status_only_changes_the_requested_task(mcp_client: Client[Any]) -> None:
    first = await _create(mcp_client, title="First")
    second = await _create(mcp_client, title="Second")

    await mcp_client.call_tool(
        "update_task_status", {"task_id": second["task_id"], "status": "done"}
    )

    assert database.get_all_tasks() == [first, {**second, "status": "done"}]


async def test_update_task_status_changes_nothing_but_the_status(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="Keep", priority="high", description="Intact")

    result = await mcp_client.call_tool(
        "update_task_status", {"task_id": task["task_id"], "status": "in_progress"}
    )

    updated = result.data
    assert {k: v for k, v in updated.items() if k != "status"} == {
        k: v for k, v in task.items() if k != "status"
    }


async def test_update_task_status_reports_an_unknown_id_as_an_error_result(
    mcp_client: Client[Any],
) -> None:
    result = await mcp_client.call_tool(
        "update_task_status", {"task_id": "does-not-exist", "status": "done"}
    )

    assert result.data == {"error": "the task_id does-not-exist does not exist"}
    assert result.is_error is False  # an application-level error, not a protocol failure


async def test_update_task_status_with_an_unknown_id_creates_no_row(
    mcp_client: Client[Any],
) -> None:
    await mcp_client.call_tool("update_task_status", {"task_id": "ghost", "status": "done"})

    assert database.get_all_tasks() == []


@pytest.mark.parametrize("bad_status", ["to do", "progress", "DONE", "Done", "", "completed"])
async def test_update_task_status_rejects_a_status_outside_the_allowed_set(
    mcp_client: Client[Any], bad_status: str
) -> None:
    """The ``Literal`` type is the validation: the database is never reached."""
    task = await _create(mcp_client)

    with pytest.raises(ToolError, match="status"):
        await mcp_client.call_tool(
            "update_task_status", {"task_id": task["task_id"], "status": bad_status}
        )

    assert database.get_all_tasks() == [task]


async def test_update_task_status_requires_both_arguments(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError, match="status"):
        await mcp_client.call_tool("update_task_status", {"task_id": "1"})
    with pytest.raises(ToolError, match="task_id"):
        await mcp_client.call_tool("update_task_status", {"status": "done"})


async def test_calling_an_unknown_tool_is_an_error(mcp_client: Client[Any]) -> None:
    with pytest.raises(ToolError, match="Unknown tool"):
        await mcp_client.call_tool("delete_task", {"task_id": "1"})


# ------------------------------------------------------------------------- whole workflow


async def test_full_task_lifecycle(mcp_client: Client[Any]) -> None:
    """Create a task, see it listed, move it through every status, and list it again."""
    assert (await mcp_client.call_tool("list_tasks")).data == []

    task = await _create(mcp_client, title="Ship v0.1.0", priority="high")
    assert (await mcp_client.call_tool("list_tasks")).data == [task]

    for status in ("in_progress", "done"):
        updated = (
            await mcp_client.call_tool(
                "update_task_status", {"task_id": task["task_id"], "status": status}
            )
        ).data
        assert updated["status"] == status
        assert (await mcp_client.call_tool("list_tasks")).data == [updated]


async def test_two_clients_share_the_same_database(task_db: Path) -> None:
    async with Client(server.mcp) as writer, Client(server.mcp) as reader:
        task = await _create(writer, title="Shared")

        assert (await reader.call_tool("list_tasks")).data == [task]


# ------------------------------------------------------- the tools as plain Python functions


def test_tool_functions_can_be_called_directly(task_db: Path) -> None:
    created = server.create_task("Direct call", priority="low")

    assert server.list_tasks() == [created]
    assert server.update_task_status(created["task_id"], "done") == {**created, "status": "done"}


def test_create_task_function_uses_the_documented_defaults(task_db: Path) -> None:
    task = server.create_task("Only a title")

    assert (task["priority"], task["description"], task["status"]) == ("medium", "", "todo")


# ------------------------------------------------------------------------ storage failures


async def test_server_creates_the_data_directory_and_table_on_start_up(db: Path) -> None:
    """Fresh checkout: neither data/ nor the tasks table exists before the server starts."""
    assert not db.parent.exists()

    async with Client(server.mcp) as client:
        assert (await client.call_tool("list_tasks")).data == []

    assert await asyncio.to_thread(db.is_file)


async def test_first_tool_call_works_on_a_fresh_checkout(db: Path) -> None:
    async with Client(server.mcp) as client:
        task = await _create(client, title="First ever task")

        assert (await client.call_tool("list_tasks")).data == [task]


async def test_start_up_keeps_tasks_from_an_earlier_run(task_db: Path) -> None:
    """Restarting the server must never wipe or alter what is already stored."""
    async with Client(server.mcp) as first_run:
        task = await _create(first_run, title="Survives a restart")

    async with Client(server.mcp) as second_run:
        assert (await second_run.call_tool("list_tasks")).data == [task]


async def test_start_up_works_when_only_the_data_directory_exists(empty_data_dir: Path) -> None:
    """The directory is there but the table is not (for example, an empty data/ folder)."""
    async with Client(server.mcp) as client:
        assert (await client.call_tool("list_tasks")).data == []


def test_the_server_registers_its_lifespan() -> None:
    assert server.lifespan is not None
    assert server.mcp.name == "MCP SERVER ACL"


async def test_a_duplicate_id_surfaces_as_a_tool_error(
    mcp_client: Client[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """If an id ever collided, the failure must be reported, not swallowed."""
    monkeypatch.setattr(server, "uuid4", lambda: "fixed-id")
    await _create(mcp_client, title="First")

    with pytest.raises(ToolError, match="UNIQUE constraint failed"):
        await _create(mcp_client, title="Second")

    with sqlite3.connect(database.db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM tasks").fetchone() == (1,)
    conn.close()
