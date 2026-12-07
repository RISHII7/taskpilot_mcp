"""Tests for the demo client.

The module-level ``client`` is pointed at the server through FastMCP's in-memory transport, so
every helper runs unchanged but no network and no running server are needed. Storage is a
temporary database (see ``conftest.py``).
"""

import asyncio
import runpy
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pytest
from fastmcp import Client, FastMCP
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.exceptions import ToolError

from taskpilot_mcp import client as demo
from taskpilot_mcp import database, server

STATUSES = ["todo", "in_progress", "done"]


@pytest.fixture
def connected(task_db: Path, monkeypatch: pytest.MonkeyPatch) -> Client[Any]:
    """Make the client module talk to the real server in memory, on an empty database."""
    in_memory: Client[Any] = Client(server.mcp)
    monkeypatch.setattr(demo, "client", in_memory)
    return in_memory


def _saved(task_id: str = "1", status: str = "todo") -> dict[str, str]:
    task = {
        "task_id": task_id,
        "title": f"Task {task_id}",
        "description": "",
        "priority": "medium",
        "status": status,
    }
    database.save_task(task)
    return task


# --------------------------------------------------------------------------- configuration


def _client_url() -> str:
    transport = demo.client.transport
    assert isinstance(transport, StreamableHttpTransport)
    return transport.url


def test_client_targets_the_documented_server_url() -> None:
    """The default (unpatched) client must point at the address server.py serves."""
    assert _client_url() == "http://127.0.0.1:8000/mcp"


def test_server_main_block_serves_the_port_the_client_connects_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run server.py as a script with FastMCP.run stubbed out, and compare the ports."""
    calls: list[dict[str, Any]] = []

    def fake_run(self: FastMCP[Any], **kwargs: Any) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(FastMCP, "run", fake_run)

    runpy.run_path(server.__file__, run_name="__main__")

    assert calls == [{"transport": "http", "host": "127.0.0.1", "port": 8000}]
    assert urlparse(_client_url()).port == calls[0]["port"]


def test_client_main_block_runs_main_in_one_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run client.py as a script with asyncio.run stubbed out: exactly one call, for main()."""
    runs: list[str] = []

    def fake_run(coroutine: Any) -> None:
        runs.append(coroutine.__qualname__)
        coroutine.close()  # never awaited here; close it to avoid a "never awaited" warning

    monkeypatch.setattr(asyncio, "run", fake_run)

    runpy.run_path(demo.__file__, run_name="__main__")

    assert runs == ["main"]


# ----------------------------------------------------------------------- get_tools_from_server


async def test_get_tools_from_server_returns_the_three_tools(connected: Client[Any]) -> None:
    tools = await demo.get_tools_from_server()

    assert {tool.name for tool in tools} == {"create_task", "list_tasks", "update_task_status"}


async def test_get_tools_from_server_prints_each_tool_name(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    await demo.get_tools_from_server()

    printed = capsys.readouterr().out.split()
    assert sorted(printed) == ["create_task", "list_tasks", "update_task_status"]


# ---------------------------------------------------------------------- create_task_using_mcp


async def test_create_task_using_mcp_returns_the_stored_task(connected: Client[Any]) -> None:
    task = await demo.create_task_using_mcp()

    assert task["title"] == "Record MCP Tutorial"
    assert task["priority"] == "high"
    assert task["description"] == "Create a YouTube tutorial about MCP"
    assert task["status"] == "todo"
    assert database.get_all_tasks() == [task]


async def test_create_task_using_mcp_returns_the_server_generated_id(
    connected: Client[Any],
) -> None:
    task = await demo.create_task_using_mcp()

    assert task["task_id"]
    assert task["task_id"] != "26f5a22e-4944-470d-9cbc-06c75a5227a1"


async def test_create_task_using_mcp_prints_the_result(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    task = await demo.create_task_using_mcp()

    assert task["task_id"] in capsys.readouterr().out


async def test_create_task_using_mcp_can_be_repeated(connected: Client[Any]) -> None:
    first = await demo.create_task_using_mcp()
    second = await demo.create_task_using_mcp()

    assert first["task_id"] != second["task_id"]
    assert len(database.get_all_tasks()) == 2


# ----------------------------------------------------------------------- list_tasks_using_mcp


async def test_list_tasks_using_mcp_returns_an_empty_list_for_a_new_database(
    connected: Client[Any],
) -> None:
    assert await demo.list_tasks_using_mcp() == []


async def test_list_tasks_using_mcp_returns_every_task(connected: Client[Any]) -> None:
    saved = [_saved("1"), _saved("2", status="done")]

    assert await demo.list_tasks_using_mcp() == saved


async def test_list_tasks_using_mcp_prints_a_heading_and_the_tasks(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _saved("visible-id")

    await demo.list_tasks_using_mcp()

    out = capsys.readouterr().out
    assert out.startswith("these are all the tasks:")
    assert "visible-id" in out


# ------------------------------------------------------------------ update_task_status_from_mcp


async def test_update_task_status_from_mcp_defaults_to_in_progress(connected: Client[Any]) -> None:
    saved = _saved("1")

    updated = await demo.update_task_status_from_mcp("1")

    assert updated == {**saved, "status": "in_progress"}
    assert database.get_all_tasks() == [updated]


@pytest.mark.parametrize("status", STATUSES)
async def test_update_task_status_from_mcp_sets_the_requested_status(
    connected: Client[Any], status: str
) -> None:
    _saved("1")

    updated = await demo.update_task_status_from_mcp("1", status)

    assert updated["status"] == status


async def test_update_task_status_from_mcp_updates_only_the_given_task(
    connected: Client[Any],
) -> None:
    other = _saved("other")
    _saved("target")

    await demo.update_task_status_from_mcp("target", "done")

    by_id = {t["task_id"]: t for t in database.get_all_tasks()}
    assert by_id["other"] == other
    assert by_id["target"]["status"] == "done"


async def test_update_task_status_from_mcp_prints_the_result(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _saved("1")

    await demo.update_task_status_from_mcp("1", "done")

    out = capsys.readouterr().out
    assert "testing update normally" in out
    assert "'status': 'done'" in out


async def test_update_task_status_from_mcp_raises_for_an_unknown_id(connected: Client[Any]) -> None:
    """An {"error": ...} reply must not be swallowed: the caller has to see the failure."""
    with pytest.raises(RuntimeError, match="the task_id ghost does not exist"):
        await demo.update_task_status_from_mcp("ghost")


async def test_update_task_status_from_mcp_leaves_the_database_alone_on_error(
    connected: Client[Any],
) -> None:
    saved = _saved("1")

    with pytest.raises(RuntimeError):
        await demo.update_task_status_from_mcp("ghost", "done")

    assert database.get_all_tasks() == [saved]


async def test_update_task_status_from_mcp_rejects_an_invalid_status(
    connected: Client[Any],
) -> None:
    saved = _saved("1")

    with pytest.raises(ToolError, match="status"):
        await demo.update_task_status_from_mcp("1", "to do")

    assert database.get_all_tasks() == [saved]


# ------------------------------------------------------------------------------------ main()


async def test_main_creates_a_task_and_moves_it_to_in_progress(connected: Client[Any]) -> None:
    await demo.main()

    (task,) = database.get_all_tasks()
    assert task["title"] == "Record MCP Tutorial"
    assert task["status"] == "in_progress"


async def test_main_updates_the_task_it_created_not_a_hardcoded_id(connected: Client[Any]) -> None:
    """Regression: the demo used to update a fixed UUID that a fresh database does not hold."""
    _saved("26f5a22e-4944-470d-9cbc-06c75a5227a1")  # the old hardcoded id, left untouched
    _saved("30a1197d-25ba-4d47-9325-d7c91e475d2e")  # the second one it used to hardcode

    await demo.main()

    by_title = {t["title"]: t for t in database.get_all_tasks()}
    assert by_title["Record MCP Tutorial"]["status"] == "in_progress"
    assert by_title["Task 26f5a22e-4944-470d-9cbc-06c75a5227a1"]["status"] == "todo"
    assert by_title["Task 30a1197d-25ba-4d47-9325-d7c91e475d2e"]["status"] == "todo"


async def test_main_runs_against_an_empty_database_without_error(connected: Client[Any]) -> None:
    await demo.main()  # must not raise


async def test_main_can_run_twice(connected: Client[Any]) -> None:
    await demo.main()
    await demo.main()

    tasks = database.get_all_tasks()
    assert len(tasks) == 2
    assert {t["status"] for t in tasks} == {"in_progress"}


async def test_main_lists_the_tasks_before_between_and_after_the_changes(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    await demo.main()

    out = capsys.readouterr().out
    assert out.count("these are all the tasks:") == 3
    assert "create_task" in out  # the tool list printed first
    assert "testing update normally" in out


async def test_main_shows_the_final_status_in_its_last_listing(
    connected: Client[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    await demo.main()

    last_listing = capsys.readouterr().out.rsplit("these are all the tasks:", 1)[1]
    assert "'status': 'in_progress'" in last_listing
    assert "'status': 'todo'" not in last_listing


async def test_main_stops_with_an_error_when_the_update_cannot_find_the_task(
    connected: Client[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def vanished_task() -> dict[str, str]:
        return {"task_id": "vanished"}

    monkeypatch.setattr(demo, "create_task_using_mcp", vanished_task)

    with pytest.raises(RuntimeError, match="vanished"):
        await demo.main()


async def test_main_fails_clearly_when_the_server_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nothing listens on this port, so connecting must raise instead of hanging."""
    monkeypatch.setattr(demo, "client", Client("http://127.0.0.1:9/mcp"))

    with pytest.raises(Exception):  # noqa: B017, PT011 - the exact type is a transport detail
        await demo.main()
