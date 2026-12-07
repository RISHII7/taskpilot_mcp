"""Tests for the ``taskpilot-mcp`` command (``taskpilot_mcp.cli``).

Nothing here starts a real server or calls a model: ``server.run`` and the chat are replaced by
recorders, and ``tasks`` talks to the real tools over an in-memory transport.
"""

import runpy
import sys
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastmcp import Client

from taskpilot_mcp import cli, config, database, server
from taskpilot_mcp import langchain_client as agent


@pytest.fixture(autouse=True)
def no_address_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start every test from the default address, whatever the real environment holds."""
    for name in (config.HOST_ENV, config.PORT_ENV, config.URL_ENV, config.FASTMCP_HOST_ENV):
        monkeypatch.delenv(name, raising=False)


# ------------------------------------------------------------------------------ the command line


def test_no_subcommand_prints_the_help_and_succeeds(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 0

    out = capsys.readouterr().out
    assert "usage: taskpilot-mcp" in out
    for command in ("serve", "chat", "tasks"):
        assert command in out


def test_the_version_is_printed_and_the_program_exits(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])

    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"taskpilot-mcp {metadata.version('taskpilot-mcp')}"


def test_the_version_is_unknown_when_the_package_is_not_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(_name: str) -> str:
        raise metadata.PackageNotFoundError

    monkeypatch.setattr(metadata, "version", missing)

    assert cli._version() == "unknown"


def test_an_unknown_subcommand_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["nonsense"])

    assert stop.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_every_subcommand_has_its_own_help(capsys: pytest.CaptureFixture[str]) -> None:
    for command in ("serve", "chat", "tasks"):
        with pytest.raises(SystemExit) as stop:
            cli.main([command, "--help"])
        assert stop.value.code == 0
    assert "--port" in capsys.readouterr().out


def test_python_dash_m_runs_the_same_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["taskpilot_mcp", "--version"])

    with pytest.raises(SystemExit) as stop:
        runpy.run_module("taskpilot_mcp", run_name="__main__")

    assert stop.value.code == 0
    assert capsys.readouterr().out.startswith("taskpilot-mcp ")


def test_the_console_script_points_at_the_cli() -> None:
    scripts = {
        entry.name: entry.value
        for entry in metadata.entry_points(group="console_scripts")
        if entry.name == "taskpilot-mcp"
    }
    assert scripts == {"taskpilot-mcp": "taskpilot_mcp.cli:main"}


# --------------------------------------------------------------------------------------- serve


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Replace ``server.run`` with a recorder."""
    calls: list[dict[str, Any]] = []

    def record(host: str | None = None, port: int | None = None) -> None:
        calls.append({"host": host, "port": port})

    monkeypatch.setattr(server, "run", record)
    return calls


def test_serve_uses_the_settings_when_no_option_is_given(served: list[dict[str, Any]]) -> None:
    assert cli.main(["serve"]) == 0
    assert served == [{"host": None, "port": None}]  # run() then reads the environment itself


def test_serve_options_are_passed_on(served: list[dict[str, Any]]) -> None:
    assert cli.main(["serve", "--host", "0.0.0.0", "--port", "9100"]) == 0  # noqa: S104
    assert served == [{"host": "0.0.0.0", "port": 9100}]  # noqa: S104


@pytest.mark.parametrize("bad", ["0", "65536", "eight", "-1", ""])
def test_serve_rejects_a_bad_port_option(
    bad: str, served: list[dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["serve", "--port", bad])

    assert stop.value.code == 2
    assert "--port must be a whole number from 1 to 65535" in capsys.readouterr().err
    assert served == []


def test_serve_reports_a_bad_setting_and_exits_with_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no recorder, the real run() reads the bad variable and the command reports it."""
    monkeypatch.setenv(config.PORT_ENV, "x")

    assert cli.main(["serve"]) == 2

    err = capsys.readouterr().err
    assert err.startswith("taskpilot-mcp: error: TASKPILOT_PORT must be a whole number")
    assert err.count("\n") == 1


def test_serve_stops_quietly_on_ctrl_c(monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupted(**_kwargs: Any) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(server, "run", interrupted)

    assert cli.main(["serve"]) == 0


def test_serve_reports_a_port_that_is_taken(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def taken(**_kwargs: Any) -> None:
        raise OSError("address already in use")

    monkeypatch.setattr(server, "run", taken)

    assert cli.main(["serve"]) == 1
    assert "could not start the server: address already in use" in capsys.readouterr().err


def test_serve_reports_a_web_server_that_exits_with_an_error_code(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """When the port is taken the web server logs it and exits with code 3."""

    def cannot_bind(**_kwargs: Any) -> None:
        raise SystemExit(3)

    monkeypatch.setattr(server, "run", cannot_bind)

    assert cli.main(["serve"]) == 1

    err = capsys.readouterr().err
    assert err.startswith("taskpilot-mcp: error: the server could not start")
    assert "--port or TASKPILOT_PORT" in err


@pytest.mark.parametrize("code", [0, None])
def test_serve_treats_a_clean_web_server_exit_as_success(
    code: int | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def clean_exit(**_kwargs: Any) -> None:
        raise SystemExit(code)

    monkeypatch.setattr(server, "run", clean_exit)

    assert cli.main(["serve"]) == 0


# --------------------------------------------------------------------------------------- tasks


@pytest.fixture
def in_memory_server(task_db: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point ``tasks`` at the real tools, in process, on an empty temporary database."""
    monkeypatch.setattr(cli, "_client", lambda: Client(server.mcp))
    return task_db


def test_tasks_says_so_when_there_are_none(
    in_memory_server: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["tasks"]) == 0
    assert "No tasks yet." in capsys.readouterr().out


def test_tasks_prints_every_task(
    in_memory_server: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for number, status in enumerate(("todo", "in_progress", "done")):
        database.save_task(
            {
                "task_id": f"id-{number}",
                "title": f"Task number {number}",
                "description": "",
                "priority": "high",
                "status": status,
            }
        )

    assert cli.main(["tasks"]) == 0

    out = capsys.readouterr().out
    for number, status in enumerate(("todo", "in_progress", "done")):
        assert f"Task number {number}" in out
        assert status in out


def test_tasks_reports_an_unreachable_server_with_the_way_to_start_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "_client", lambda: Client("http://127.0.0.1:9/mcp"))

    assert cli.main(["tasks"]) == 1

    err = capsys.readouterr().err
    assert err.startswith("taskpilot-mcp: error: could not read the tasks")
    assert "Start it with: taskpilot-mcp serve" in err


def test_tasks_reports_an_unexpected_reply(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    class Fake:
        async def __aenter__(self) -> "Fake":
            return self

        async def __aexit__(self, *_exc: object) -> None:
            return None

        async def call_tool(self, _name: str) -> SimpleNamespace:
            return SimpleNamespace(data={"not": "a list"})

    monkeypatch.setattr(cli, "_client", Fake)

    assert cli.main(["tasks"]) == 1
    assert "something other than a list" in capsys.readouterr().err


def test_the_default_client_follows_the_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.URL_ENV, "http://example.test:7000/mcp")

    transport = cli._client().transport

    assert getattr(transport, "url", None) == "http://example.test:7000/mcp"


# ---------------------------------------------------------------------------------------- chat


@pytest.fixture
def chat_ready(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A chat that starts and ends at once; the list records what was called."""
    calls: list[str] = []

    async def fake_chat() -> None:
        calls.append("chat")

    monkeypatch.setattr(agent, "build_model", lambda: calls.append("model"))
    monkeypatch.setattr(agent, "make_output_safe", lambda: calls.append("safe"))
    monkeypatch.setattr(agent, "main2", fake_chat)
    return calls


def test_chat_checks_the_key_then_runs_the_chat(chat_ready: list[str]) -> None:
    assert cli.main(["chat"]) == 0
    assert chat_ready == ["model", "safe", "chat"]


def test_chat_stops_before_anything_else_when_the_key_is_missing(
    chat_ready: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_key() -> None:
        raise RuntimeError("NVIDIA_API_KEY is not set.")

    monkeypatch.setattr(agent, "build_model", no_key)

    assert cli.main(["chat"]) == 1

    assert capsys.readouterr().err == "taskpilot-mcp: error: NVIDIA_API_KEY is not set.\n"
    assert chat_ready == []


def test_chat_ends_with_a_goodbye_on_ctrl_c(
    chat_ready: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def interrupted() -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(agent, "main2", interrupted)

    assert cli.main(["chat"]) == 0
    assert "Goodbye!" in capsys.readouterr().out


def test_chat_reports_a_failed_connection_with_the_way_to_start_the_server(
    chat_ready: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def refused() -> None:
        raise RuntimeError("Client failed to connect: All connection attempts failed")

    monkeypatch.setattr(agent, "main2", refused)

    assert cli.main(["chat"]) == 1

    err = capsys.readouterr().err
    assert "could not run the chat: Client failed to connect" in err
    assert "Start it with: taskpilot-mcp serve" in err


def test_a_bad_url_setting_is_reported_by_the_chat_import(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The chat module builds its adapter on import; a bad TASKPILOT_URL must end as one line."""
    monkeypatch.setenv(config.URL_ENV, "not-a-url")
    monkeypatch.delitem(sys.modules, "taskpilot_mcp.langchain_client")
    monkeypatch.delattr("taskpilot_mcp.langchain_client", raising=False)

    assert cli.main(["chat"]) == 2

    assert "TASKPILOT_URL must be an http:// or https:// URL" in capsys.readouterr().err
