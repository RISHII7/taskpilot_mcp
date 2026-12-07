"""The ``taskpilot-mcp`` command.

Three subcommands, one for each thing the project does:

* ``taskpilot-mcp serve``: run the MCP server (``--host`` and ``--port`` override the
  ``TASKPILOT_HOST`` and ``TASKPILOT_PORT`` settings, see :mod:`taskpilot_mcp.config`).
* ``taskpilot-mcp chat``: the interactive agent chat. Needs ``NVIDIA_API_KEY`` and a running server.
* ``taskpilot-mcp tasks``: print the task table. Needs a running server, but no model and no key.

``taskpilot-mcp --version`` prints the installed version, and running the command without a
subcommand prints the help. ``python -m taskpilot_mcp`` is the same command.

Exit codes: ``0`` success (also Ctrl+C on ``serve`` and ``chat``), ``1`` the work could not be done
(the server is unreachable, the API key is missing, the port is taken), ``2`` a bad option or
setting. Errors go to standard error as one line starting with ``taskpilot-mcp: error:``.

The heavy imports (the LangChain stack) happen inside the subcommand that needs them, so
``serve`` and ``tasks`` start quickly and ``--help`` loads nothing.
"""

import argparse
import asyncio
import sys
from collections.abc import Sequence
from importlib import metadata
from typing import Any

from fastmcp import Client

from taskpilot_mcp import config, ui

PROG = "taskpilot-mcp"
_START_HINT = f"Is the server running? Start it with: {PROG} serve"


def _version() -> str:
    try:
        return metadata.version("taskpilot-mcp")
    except metadata.PackageNotFoundError:  # not installed, for example run from a bare checkout
        return "unknown"


def _fail(message: str, code: int = 1) -> int:
    """Print one error line to standard error and return the exit code."""
    print(f"{PROG}: error: {message}", file=sys.stderr)  # noqa: T201
    return code


def _port(text: str) -> int:
    """``--port`` value: a whole number from 1 to 65535, with a clear message otherwise."""
    try:
        return config.parse_port(text, "--port")
    except config.ConfigError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    """Describe the command line."""
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="TaskPilot MCP: an MCP task server and an AI chat that uses it.",
        epilog="Settings come from the environment; see docs/configuration.md.",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {_version()}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    serve = commands.add_parser(
        "serve",
        help="run the MCP server",
        description="Run the MCP server until you press Ctrl+C. By default it listens on "
        "127.0.0.1:8000 and serves http://127.0.0.1:8000/mcp.",
    )
    serve.add_argument(
        "--host", help="interface to listen on (default: TASKPILOT_HOST, else 127.0.0.1)"
    )
    serve.add_argument(
        "--port", type=_port, help="port to listen on (default: TASKPILOT_PORT, else 8000)"
    )
    serve.set_defaults(handler=_serve)

    chat = commands.add_parser(
        "chat",
        help="chat with the AI task assistant",
        description="Open the interactive chat. The server must be running, and NVIDIA_API_KEY "
        "must be set (in the environment or in a .env file).",
    )
    chat.set_defaults(handler=_chat)

    tasks = commands.add_parser(
        "tasks",
        help="show the tasks",
        description="Print the task table. The server must be running; no model or key is needed.",
    )
    tasks.set_defaults(handler=_tasks)
    return parser


def _serve(args: argparse.Namespace) -> int:
    from taskpilot_mcp import server  # noqa: PLC0415  (loaded only when serving)

    try:
        server.run(host=args.host, port=args.port)
    except KeyboardInterrupt:  # Ctrl+C is how the server is stopped
        return 0
    except OSError as error:
        return _fail(f"could not start the server: {error}")
    except SystemExit as stop:
        # The web server logs the reason and then exits with a code (3 when it cannot bind), most
        # often because the port is taken. Report it as one line with the way out.
        if stop.code in (0, None):
            return 0
        return _fail(
            "the server could not start (see the message above). If the port is taken, choose "
            "another with --port or TASKPILOT_PORT."
        )
    return 0


def _chat(_args: argparse.Namespace) -> int:
    # Importing this module also reads a .env file, so the key and the URL are in place after it.
    from taskpilot_mcp import langchain_client  # noqa: PLC0415  (the heavy LangChain imports)

    try:
        langchain_client.build_model()  # fail on a missing key before anything is opened
    except RuntimeError as error:
        return _fail(str(error))

    langchain_client.make_output_safe()
    try:
        asyncio.run(langchain_client.main2())
    except KeyboardInterrupt:
        ui.goodbye()
    except Exception as error:  # a failed connection must end as one clear line
        return _fail(f"could not run the chat: {error}. {_START_HINT}")
    return 0


def _client() -> Client[Any]:
    """The client ``tasks`` uses. A function so the tests can point it at an in-memory server."""
    return Client(config.resolve_url())


async def _list_tasks() -> list[dict[str, Any]]:
    async with _client() as client:
        result = await client.call_tool("list_tasks")
    data = result.data
    if not isinstance(data, list):
        raise TypeError("the list_tasks tool returned something other than a list")
    return data


def _tasks(_args: argparse.Namespace) -> int:
    try:
        tasks = asyncio.run(_list_tasks())
    except Exception as error:  # any failure to read the list ends as one line
        return _fail(f"could not read the tasks: {error}. {_START_HINT}")
    ui.show_tasks(tasks)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command and return its exit code.

    Args:
        argv: The arguments after the program name; defaults to ``sys.argv[1:]``.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return int(args.handler(args))
    except config.ConfigError as error:  # a bad TASKPILOT_* setting
        return _fail(str(error), code=2)
