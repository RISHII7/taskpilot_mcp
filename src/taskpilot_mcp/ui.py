"""Terminal presentation and input for the agent chat, built on ``rich`` and ``prompt_toolkit``.

Every output function takes an optional ``out`` console (default: the shared :data:`console`), so
the tests can capture the output in a plain buffer. Nothing here talks to the model or the MCP
server; it only turns values into styled terminal output and reads the user's line.

Two safety rules apply to everything below:

* Text that comes from the model, the user or the database is always wrapped in
  :class:`rich.text.Text` (or rendered as Markdown), never passed as a markup string. A task titled
  ``[red]oops[/]`` prints literally instead of changing colours.
* Decoration outside rich's own boxes is plain ASCII, and rich falls back to ASCII boxes on a
  console that cannot draw the Unicode ones (for example a cp1252 pipe).
"""

import asyncio
import html
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory, History, InMemoryHistory
from rich import box
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.status import Status
from rich.table import Table
from rich.text import Text

#: Shared console. It looks up ``sys.stdout`` each time it prints, so redirected and captured
#: output work.
console = Console()

#: Colour of each task status, matching the values ``update_task_status`` accepts.
STATUS_STYLES: Mapping[str, str] = {"todo": "yellow", "in_progress": "cyan", "done": "green"}

#: Task ids are UUIDs; this many leading characters are enough to tell them apart on screen.
SHORT_ID_LENGTH = 8

#: The chat's slash commands and what each does.
COMMANDS: Mapping[str, str] = {
    "/tasks": "show your tasks (straight from the database, no model call)",
    "/clear": "start a new conversation",
    "/help": "show this help",
    "/quit": "leave the chat (q and exit also work)",
}

#: Everything that ends the chat once normalised.
QUIT_WORDS = frozenset({"q", "quit", "exit", "/q", "/quit", "/exit"})

#: Longest error text shown in the error panel.
MAX_ERROR_LENGTH = 500


def _out(out: Console | None) -> Console:
    return console if out is None else out


# ------------------------------------------------------------------------------------ output


def banner(model: str, tool_names: Sequence[str], out: Console | None = None) -> None:
    """Print the welcome panel: the model in use, the tools it can call and how to get help."""
    body = Text()
    body.append("model  ", style="dim")
    body.append(model, style="bold")
    body.append("\ntools  ", style="dim")
    body.append(", ".join(tool_names) if tool_names else "none")
    body.append("\n\nAsk about your tasks in plain language. Type ", style="dim")
    body.append("/help", style="bold")
    body.append(" for commands, ", style="dim")
    body.append("q", style="bold")
    body.append(" to quit.", style="dim")
    _out(out).print(Panel(body, title="TaskPilot", title_align="left", border_style="cyan"))


def help_panel(out: Console | None = None) -> None:
    """Print the list of slash commands."""
    table = Table(box=None, show_header=False, pad_edge=False)
    table.add_column(no_wrap=True, style="bold cyan")
    table.add_column()
    for command, description in COMMANDS.items():
        table.add_row(command, Text(description))
    _out(out).print(Panel(table, title="Commands", title_align="left", border_style="blue"))


def thinking(out: Console | None = None) -> Status:
    """Return a spinner to wrap a model call: ``with thinking() as spinner: ...``."""
    return _out(out).status("Thinking...", spinner="dots")


def tool_call_line(name: str, args: Mapping[str, Any], out: Console | None = None) -> None:
    """Print one dim line describing a tool the agent called, with its arguments."""
    rendered = ", ".join(f"{key}={value!r}" for key, value in args.items())
    line = Text("  -> ", style="dim")
    line.append(name, style="bold")
    line.append(f"({rendered})", style="dim")
    _out(out).print(line)


def tools_table(tools: Sequence[tuple[str, str]], out: Console | None = None) -> None:
    """Print the available tools as a name / description table."""
    table = Table(box=box.SIMPLE_HEAD, header_style="bold", pad_edge=False)
    table.add_column("Tool", no_wrap=True)
    table.add_column("Description")
    for name, description in tools:
        table.add_row(Text(name, style="bold"), Text(description))
    _out(out).print(table)


def answer(markdown: str, out: Console | None = None) -> None:
    """Print the agent's answer, rendering its Markdown inside a panel."""
    _out(out).print(
        Panel(Markdown(markdown), title="TaskPilot", title_align="left", border_style="green")
    )


def error(message: str, out: Console | None = None) -> None:
    """Print an error in a red panel, with a hint when it looks like a rate limit.

    The text is shortened, and shown literally (never parsed as markup).
    """
    shown = message if len(message) <= MAX_ERROR_LENGTH else message[:MAX_ERROR_LENGTH] + "..."
    body = Text(shown)
    if "429" in message or "rate limit" in message.lower():
        body.append(
            "\n\nThe free NVIDIA tier allows about 40 requests per minute. Wait a moment and try "
            "again.",
            style="yellow",
        )
    _out(out).print(
        Panel(body, title="Something went wrong", title_align="left", border_style="red")
    )


def unknown_command(line: str, out: Console | None = None) -> None:
    """Tell the user a slash command does not exist."""
    message = Text(f"Unknown command {line.split(maxsplit=1)[0]!r}. Type ")
    message.append("/help", style="bold")
    message.append(" to see the commands.")
    _out(out).print(message)


def user_line(text: str, out: Console | None = None) -> None:
    """Echo a question the program asks on the user's behalf, in the style of the prompt."""
    line = Text.assemble(("You", "bold cyan"), " > ")
    line.append(text)
    _out(out).print(line)


def notice(text: str, out: Console | None = None) -> None:
    """Print a short dim status message, for example "Started a new conversation."."""
    _out(out).print(Text(text, style="dim"))


def goodbye(out: Console | None = None) -> None:
    """Print the sign-off shown when the chat ends."""
    notice("Goodbye!", out)


# ------------------------------------------------------------------------------------- tasks


def short_id(task_id: str) -> str:
    """Shorten a UUID for display; ids that are already short are kept whole."""
    return task_id if len(task_id) <= SHORT_ID_LENGTH + 4 else task_id[:SHORT_ID_LENGTH]


def tasks_table(tasks: Sequence[Mapping[str, Any]]) -> Table | Text:
    """Build a table of tasks with a colour per status, or a note if there are none."""
    if not tasks:
        return Text("No tasks yet.", style="dim")

    table = Table(box=box.ROUNDED, header_style="bold", title="Tasks", title_justify="left")
    table.add_column("ID", no_wrap=True, style="dim")
    table.add_column("Title")
    table.add_column("Priority")
    table.add_column("Status", no_wrap=True)
    for task in tasks:
        status = str(task.get("status", ""))
        table.add_row(
            short_id(str(task.get("task_id", ""))),
            Text(str(task.get("title", ""))),
            Text(str(task.get("priority", ""))),
            Text(status, style=STATUS_STYLES.get(status, "")),
        )
    return table


def show_tasks(tasks: Sequence[Mapping[str, Any]], out: Console | None = None) -> None:
    """Print the task table (see :func:`tasks_table`)."""
    _out(out).print(tasks_table(tasks))


def tasks_from_tool_content(content: object) -> list[dict[str, Any]] | None:
    """Read the tasks out of a ``list_tasks`` tool message, or return ``None``.

    The MCP adapter delivers the result as JSON text, either a plain string or a list of text
    blocks. ``None`` means "this is not a list of tasks", so callers can simply skip it.
    """
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        if not content:  # the adapter sends no blocks at all for an empty list of tasks
            return []
        text = "".join(
            str(block.get("text", "")) if isinstance(block, dict) else str(block)
            for block in content
        )
    else:
        return None

    try:
        data = json.loads(text)
    except ValueError:
        return None
    if isinstance(data, dict) and "result" in data:  # structured-output wrapper
        data = data["result"]
    if isinstance(data, list) and all(isinstance(t, dict) and "task_id" in t for t in data):
        return data
    return None


# -------------------------------------------------------------------------------------- input


def normalise(line: str) -> str:
    """Trim a typed line and lower-case it if it is a slash command or a quit word."""
    stripped = line.strip()
    lowered = stripped.lower()
    if stripped.startswith("/") or lowered in QUIT_WORDS:
        return lowered
    return stripped


def is_quit(line: str) -> bool:
    """Whether the (normalised) line ends the chat."""
    return normalise(line) in QUIT_WORDS


def is_command(line: str) -> bool:
    """Whether the line is a slash command (known or not)."""
    return normalise(line).startswith("/") and not is_quit(line)


def _interactive() -> bool:
    """True only on a real terminal; pipes, redirects and tests use plain ``input()``."""
    return sys.stdin.isatty() and sys.stdout.isatty()


_SESSIONS: dict[str, PromptSession[str]] = {}


def _history(history_file: Path | None) -> History:
    if history_file is None:
        return InMemoryHistory()
    try:
        history_file.parent.mkdir(parents=True, exist_ok=True)
        return FileHistory(str(history_file))
    except OSError:  # an unwritable data directory must not stop the chat
        return InMemoryHistory()


def _session(history_file: Path | None) -> PromptSession[str]:
    key = str(history_file)
    if key not in _SESSIONS:
        _SESSIONS[key] = PromptSession(
            history=_history(history_file),
            auto_suggest=AutoSuggestFromHistory(),
            completer=WordCompleter(list(COMMANDS), sentence=True),
        )
    return _SESSIONS[key]


async def read_line(
    label: str = "You", *, history_file: Path | None = None, toolbar: str = ""
) -> str:
    """Read one line from the user without blocking the event loop.

    On a real terminal this is a ``prompt_toolkit`` prompt: arrow-key history (kept in
    ``history_file``), line editing, ghost-text suggestions from earlier lines, tab-completion of
    the slash commands and an optional hint bar. Anywhere else (a pipe, a redirect, the tests) it
    falls back to plain ``input()`` in a worker thread.

    Raises:
        EOFError: On Ctrl+D or the end of piped input.
        KeyboardInterrupt: On Ctrl+C.
    """
    if _interactive():
        prompt = HTML(f"<b><ansicyan>{html.escape(label)}</ansicyan></b> &gt; ")
        return await _session(history_file).prompt_async(prompt, bottom_toolbar=toolbar or None)
    return await asyncio.to_thread(console.input, Text.assemble((label, "bold cyan"), " > "))
