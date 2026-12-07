"""Tests for the terminal UI helpers (``taskpilot_mcp.ui``).

Output functions are checked through an in-memory ``rich`` console, so nothing depends on a real
terminal. ``prompt_toolkit`` needs a real terminal, so its session is replaced by a recording
stand-in; what matters here is that it is given the right history, completion and prompt.
"""

import builtins
import io
import json
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.history import FileHistory, InMemoryHistory
from rich.console import Console
from rich.table import Table
from rich.text import Text

from taskpilot_mcp import ui

WIDE = 120
TASK_ID = "903f8f6b-4ed5-4ffa-903c-75ab880d3d42"


def make_console(width: int = 80, *, colour: bool = False) -> tuple[Console, io.StringIO]:
    """A console that writes into a buffer; ``colour=True`` keeps the ANSI colour codes."""
    buffer = io.StringIO()
    console = Console(
        file=buffer,
        width=width,
        force_terminal=colour,
        color_system="standard" if colour else None,
    )
    return console, buffer


def render(draw: Callable[[Console], None], width: int = 80, *, colour: bool = False) -> str:
    console, buffer = make_console(width, colour=colour)
    draw(console)
    return buffer.getvalue()


def task(task_id: str = "t1", title: str = "Buy milk", status: str = "todo") -> dict[str, str]:
    return {"task_id": task_id, "title": title, "priority": "medium", "status": status}


# ---------------------------------------------------------------------------------- banner


def test_banner_shows_the_model_the_tools_and_how_to_get_help() -> None:
    out = render(lambda c: ui.banner("nvidia/some-model", ["create_task", "list_tasks"], c))

    assert "TaskPilot" in out
    assert "nvidia/some-model" in out
    assert "create_task, list_tasks" in out
    assert "/help" in out
    assert "to quit" in out


def test_banner_says_so_when_there_are_no_tools() -> None:
    out = render(lambda c: ui.banner("m", [], c))

    assert "tools  none" in out


def test_banner_prints_a_model_name_with_brackets_literally() -> None:
    out = render(lambda c: ui.banner("[red]model[/red]", ["[bold]x[/bold]"], c))

    assert "[red]model[/red]" in out
    assert "[bold]x[/bold]" in out


# ---------------------------------------------------------------------------------- help


def test_help_panel_lists_every_command_with_its_description() -> None:
    out = render(ui.help_panel, WIDE)

    assert "Commands" in out
    for command, description in ui.COMMANDS.items():
        assert command in out
        assert description in out


def test_the_commands_cover_what_the_chat_handles() -> None:
    assert set(ui.COMMANDS) == {"/tasks", "/clear", "/help", "/quit"}


# ------------------------------------------------------------------------------ tool calls


def test_tool_call_line_shows_the_tool_and_its_arguments() -> None:
    out = render(
        lambda c: ui.tool_call_line("update_task_status", {"task_id": "1", "s": "done"}, c)
    )

    assert out.strip() == "-> update_task_status(task_id='1', s='done')"


def test_tool_call_line_without_arguments() -> None:
    assert render(lambda c: ui.tool_call_line("list_tasks", {}, c)).strip() == "-> list_tasks()"


def test_tool_call_line_prints_arguments_with_brackets_literally() -> None:
    out = render(lambda c: ui.tool_call_line("create_task", {"title": "[red]x[/red]"}, c))

    assert "[red]x[/red]" in out


def test_tool_call_line_is_plain_ascii() -> None:
    out = render(lambda c: ui.tool_call_line("list_tasks", {"a": 1}, c))

    assert out.isascii()  # safe on a cp1252 console


def test_tools_table_lists_names_and_descriptions() -> None:
    tools = [("create_task", "Create a task."), ("list_tasks", "List all tasks.")]

    out = render(lambda c: ui.tools_table(tools, c), WIDE)

    for name, description in tools:
        assert name in out
        assert description in out
    assert "Tool" in out
    assert "Description" in out


def test_tools_table_prints_descriptions_with_brackets_literally() -> None:
    out = render(lambda c: ui.tools_table([("t", "see [bold]docs[/bold]")], c))

    assert "[bold]docs[/bold]" in out


# ------------------------------------------------------------------------------- the answer


def test_answer_renders_markdown_instead_of_showing_it_raw() -> None:
    out = render(lambda c: ui.answer("The task is **done**.\n\n- one\n- two", c))

    assert "**" not in out
    assert "The task is done." in out
    assert "one" in out
    assert "two" in out
    assert "TaskPilot" in out  # the panel title


def test_answer_keeps_literal_brackets() -> None:
    out = render(lambda c: ui.answer("Look: [bold]brackets[/bold] stay.", c))

    assert "[bold]brackets[/bold]" in out


# ------------------------------------------------------------------------------- the errors


def test_error_shows_the_message_in_a_titled_panel() -> None:
    out = render(lambda c: ui.error("connection reset by peer", c))

    assert "Something went wrong" in out
    assert "connection reset by peer" in out


@pytest.mark.parametrize("message", ["429 Too Many Requests", "Rate Limit exceeded", "rate limit"])
def test_error_adds_a_hint_for_rate_limits(message: str) -> None:
    out = render(lambda c: ui.error(message, c))

    assert "40 requests per minute" in out


def test_error_adds_no_hint_for_other_failures() -> None:
    out = render(lambda c: ui.error("connection reset by peer", c))

    assert "40 requests per minute" not in out


def test_error_shortens_very_long_messages() -> None:
    message = "x" * (ui.MAX_ERROR_LENGTH + 200)

    out = render(lambda c: ui.error(message, c), WIDE)

    # The long run is wrapped over several lines, so count the characters instead.
    assert out.count("x") == ui.MAX_ERROR_LENGTH
    assert "..." in out


def test_error_keeps_a_message_of_exactly_the_limit_whole() -> None:
    message = "y" * ui.MAX_ERROR_LENGTH

    out = render(lambda c: ui.error(message, c), WIDE)

    assert out.count("y") == ui.MAX_ERROR_LENGTH
    assert "..." not in out


def test_error_prints_brackets_literally() -> None:
    out = render(lambda c: ui.error("bad [/red] tag", c))  # would crash if parsed as markup

    assert "bad [/red] tag" in out


# ----------------------------------------------------------------- small lines and sign-off


def test_unknown_command_names_the_command_and_points_to_help() -> None:
    out = render(lambda c: ui.unknown_command("/nope with extra words", c))

    assert "Unknown command '/nope'" in out
    assert "extra words" not in out
    assert "/help" in out


def test_user_line_echoes_the_question_after_a_prompt() -> None:
    assert render(lambda c: ui.user_line("find my tasks", c)).strip() == "You > find my tasks"


def test_user_line_prints_brackets_literally() -> None:
    assert "[red]" in render(lambda c: ui.user_line("a [red] b", c))


def test_notice_and_goodbye() -> None:
    assert render(lambda c: ui.notice("hello", c)).strip() == "hello"
    assert render(ui.goodbye).strip() == "Goodbye!"


def test_output_goes_to_the_shared_console_by_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ui.notice("to stdout")

    assert "to stdout" in capsys.readouterr().out


def test_thinking_returns_a_spinner_that_can_be_updated() -> None:
    console, buffer = make_console()

    with ui.thinking(console) as spinner:
        spinner.update("Running list_tasks...")

    assert buffer.getvalue() == ""  # nothing is written to a non-terminal


# -------------------------------------------------------------------------------- tasks table


def test_short_id_shortens_uuids_and_keeps_short_ids() -> None:
    assert ui.short_id(TASK_ID) == "903f8f6b"
    assert ui.short_id("demo-1") == "demo-1"
    assert ui.short_id("") == ""


def test_short_id_boundary() -> None:
    limit = ui.SHORT_ID_LENGTH + 4
    assert ui.short_id("a" * limit) == "a" * limit
    assert ui.short_id("a" * (limit + 1)) == "a" * ui.SHORT_ID_LENGTH


def test_tasks_table_without_tasks_is_a_note() -> None:
    result = ui.tasks_table([])

    assert isinstance(result, Text)
    assert result.plain == "No tasks yet."


def test_tasks_table_shows_a_row_per_task() -> None:
    tasks = [task(TASK_ID, "Buy milk", "todo"), task("t2", "Call Ana", "done")]

    result = ui.tasks_table(tasks)
    out = render(lambda c: c.print(result))

    assert isinstance(result, Table)
    assert result.row_count == 2
    for column in ("ID", "Title", "Priority", "Status"):
        assert column in out
    assert "903f8f6b" in out
    assert TASK_ID not in out  # shortened
    assert "Buy milk" in out
    assert "Call Ana" in out
    assert "medium" in out


@pytest.mark.parametrize(
    ("status", "code"), [("todo", "33"), ("in_progress", "36"), ("done", "32")]
)
def test_tasks_table_colours_each_status(status: str, code: str) -> None:
    result = ui.tasks_table([task(status=status)])

    out = render(lambda c: c.print(result), colour=True)

    assert f"\x1b[{code}m{status}" in out


def test_tasks_table_leaves_an_unknown_status_uncoloured() -> None:
    result = ui.tasks_table([task(status="blocked")])

    out = render(lambda c: c.print(result), colour=True)

    assert "blocked" in out
    assert "\x1b[33mblocked" not in out
    assert "\x1b[36mblocked" not in out
    assert "\x1b[32mblocked" not in out


def test_status_styles_cover_every_status_the_server_accepts() -> None:
    assert set(ui.STATUS_STYLES) == {"todo", "in_progress", "done"}


def test_tasks_table_prints_titles_with_brackets_literally() -> None:
    result = ui.tasks_table([task(title="[red]boom[/red]")])

    out = render(lambda c: c.print(result))

    assert "[red]boom[/red]" in out


def test_tasks_table_survives_a_task_with_missing_fields() -> None:
    result = ui.tasks_table([{"task_id": "t1"}])

    out = render(lambda c: c.print(result))

    assert "t1" in out


def test_show_tasks_prints_the_table_or_the_note() -> None:
    assert "Buy milk" in render(lambda c: ui.show_tasks([task()], c))
    assert "No tasks yet." in render(lambda c: ui.show_tasks([], c))


# ------------------------------------------------------------------- reading the tool result


TASKS = [task("t1", "Buy milk"), task("t2", "Call Ana", "done")]


def test_tasks_from_a_json_string() -> None:
    assert ui.tasks_from_tool_content(json.dumps(TASKS)) == TASKS


def test_tasks_from_a_list_of_text_blocks() -> None:
    blocks = [{"type": "text", "text": json.dumps(TASKS)}]

    assert ui.tasks_from_tool_content(blocks) == TASKS


def test_tasks_from_text_split_over_several_blocks() -> None:
    text = json.dumps(TASKS)
    blocks = [{"type": "text", "text": text[:20]}, {"type": "text", "text": text[20:]}]

    assert ui.tasks_from_tool_content(blocks) == TASKS


def test_tasks_from_plain_string_blocks() -> None:
    text = json.dumps(TASKS)

    assert ui.tasks_from_tool_content([text[:10], text[10:]]) == TASKS


def test_tasks_from_the_structured_result_wrapper() -> None:
    assert ui.tasks_from_tool_content(json.dumps({"result": TASKS})) == TASKS


def test_an_empty_task_list_is_an_empty_list_not_none() -> None:
    """The adapter sends no blocks at all for an empty result; that must not look like an error."""
    assert ui.tasks_from_tool_content([]) == []
    assert ui.tasks_from_tool_content("[]") == []
    assert ui.tasks_from_tool_content('{"result": []}') == []


@pytest.mark.parametrize(
    "content",
    [
        "",  # empty text is not JSON
        "not json",
        '{"error": "boom"}',  # a dict without a result
        '{"result": "nope"}',
        '["a", "b"]',  # a list, but not of tasks
        '[{"title": "no id"}]',
        '[{"task_id": "t1"}, 5]',
        "42",
        "null",
        None,
        42,
        {"task_id": "t1"},
    ],
)
def test_content_that_is_not_a_task_list_gives_none(content: object) -> None:
    assert ui.tasks_from_tool_content(content) is None


# ------------------------------------------------------------------------------ line helpers


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("  hello  ", "hello"),
        ("Hello World", "Hello World"),  # questions keep their case
        ("/TASKS", "/tasks"),
        ("  /Help ", "/help"),
        ("Q", "q"),
        (" EXIT ", "exit"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_normalise(typed: str, expected: str) -> None:
    assert ui.normalise(typed) == expected


@pytest.mark.parametrize("line", ["q", "Q", "quit", " EXIT ", "/quit", "/q", "/exit", "/QUIT"])
def test_is_quit_accepts_every_quit_word(line: str) -> None:
    assert ui.is_quit(line)


@pytest.mark.parametrize("line", ["", "hello", "quiet", "/tasks", "q q", "please quit"])
def test_is_quit_rejects_everything_else(line: str) -> None:
    assert not ui.is_quit(line)


@pytest.mark.parametrize("line", ["/tasks", "/HELP", "  /clear", "/nope", "/tasks extra"])
def test_is_command_accepts_slash_lines(line: str) -> None:
    assert ui.is_command(line)


@pytest.mark.parametrize("line", ["", "hello", "tasks", "/quit", "/exit", "q", "a /b"])
def test_is_command_rejects_questions_and_quit_words(line: str) -> None:
    assert not ui.is_command(line)


# ----------------------------------------------------------------------------- reading input


async def test_read_line_falls_back_to_input_when_not_on_a_terminal(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(builtins, "input", lambda prompt="": "typed text")

    assert await ui.read_line() == "typed text"
    assert "You >" in capsys.readouterr().out  # the styled prompt is printed first


async def test_read_line_uses_the_label_for_the_prompt(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(builtins, "input", lambda prompt="": "x")

    await ui.read_line("Ask")

    assert "Ask >" in capsys.readouterr().out


async def test_read_line_reads_in_a_worker_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_input(prompt: str = "") -> str:
        seen.append(threading.current_thread().name)
        return "x"

    monkeypatch.setattr(builtins, "input", fake_input)

    await ui.read_line()

    assert seen
    assert seen[0] != threading.main_thread().name


async def test_read_line_passes_on_end_of_input(monkeypatch: pytest.MonkeyPatch) -> None:
    def end_of_input(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr(builtins, "input", end_of_input)

    with pytest.raises(EOFError):
        await ui.read_line()


async def test_read_line_ignores_history_and_toolbar_off_a_terminal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(builtins, "input", lambda prompt="": "x")
    history = tmp_path / "history"

    await ui.read_line(history_file=history, toolbar="hint")

    assert not history.exists()  # nothing is recorded without a real prompt


@pytest.mark.parametrize(
    ("stdin_tty", "stdout_tty"), [(True, False), (False, True), (False, False)]
)
def test_it_is_not_interactive_unless_both_ends_are_a_terminal(
    monkeypatch: pytest.MonkeyPatch, stdin_tty: bool, stdout_tty: bool
) -> None:
    class Stream:
        def __init__(self, tty: bool) -> None:
            self.tty = tty

        def isatty(self) -> bool:
            return self.tty

    monkeypatch.setattr(sys, "stdin", Stream(stdin_tty))
    monkeypatch.setattr(sys, "stdout", Stream(stdout_tty))

    assert ui._interactive() is False


def test_it_is_interactive_when_both_ends_are_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    class Terminal:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr(sys, "stdin", Terminal())
    monkeypatch.setattr(sys, "stdout", Terminal())

    assert ui._interactive() is True


class RecordingSession:
    """Stands in for ``PromptSession``: records how it was built and what it was asked."""

    instances: list["RecordingSession"] = []  # noqa: RUF012 - test double, reset per test

    def __init__(self, **options: Any) -> None:
        self.options = options
        self.prompts: list[tuple[Any, Any]] = []
        RecordingSession.instances.append(self)

    async def prompt_async(self, message: Any, bottom_toolbar: Any = None) -> str:
        self.prompts.append((message, bottom_toolbar))
        return "from the terminal"


@pytest.fixture
def fake_terminal(monkeypatch: pytest.MonkeyPatch) -> type[RecordingSession]:
    RecordingSession.instances = []
    monkeypatch.setattr(ui, "_interactive", lambda: True)
    monkeypatch.setattr(ui, "PromptSession", RecordingSession)
    monkeypatch.setattr(ui, "_SESSIONS", {})
    return RecordingSession


async def test_read_line_on_a_terminal_uses_prompt_toolkit(
    fake_terminal: type[RecordingSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(prompt: str = "") -> str:
        raise AssertionError("input() was used on a terminal")

    monkeypatch.setattr(builtins, "input", forbidden)

    assert await ui.read_line() == "from the terminal"

    message, toolbar = fake_terminal.instances[0].prompts[0]
    assert isinstance(message, HTML)
    assert "You" in message.value
    assert toolbar is None  # no hint bar unless one is given


async def test_read_line_on_a_terminal_shows_the_toolbar_when_given(
    fake_terminal: type[RecordingSession],
) -> None:
    await ui.read_line(toolbar=" model | /help ")

    assert fake_terminal.instances[0].prompts[0][1] == " model | /help "


async def test_the_prompt_label_cannot_inject_markup(
    fake_terminal: type[RecordingSession],
) -> None:
    await ui.read_line("<b>x</b> & y")

    message = fake_terminal.instances[0].prompts[0][0]
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y" in message.value


async def test_the_session_has_history_suggestions_and_command_completion(
    fake_terminal: type[RecordingSession], tmp_path: Path
) -> None:
    await ui.read_line(history_file=tmp_path / "chat_history")

    options = fake_terminal.instances[0].options
    assert isinstance(options["history"], FileHistory)
    assert isinstance(options["auto_suggest"], AutoSuggestFromHistory)
    completer = options["completer"]
    assert isinstance(completer, WordCompleter)
    assert not callable(completer.words)
    assert list(completer.words) == list(ui.COMMANDS)
    assert completer.sentence is True


async def test_one_session_is_reused_per_history_file(
    fake_terminal: type[RecordingSession], tmp_path: Path
) -> None:
    first, second = tmp_path / "a", tmp_path / "b"

    await ui.read_line(history_file=first)
    await ui.read_line(history_file=first)
    await ui.read_line(history_file=second)

    assert len(fake_terminal.instances) == 2  # arrow-key history survives between questions
    assert len(fake_terminal.instances[0].prompts) == 2


# ------------------------------------------------------------------------------------ history


def test_history_without_a_file_is_kept_in_memory() -> None:
    assert isinstance(ui._history(None), InMemoryHistory)


def test_history_with_a_file_creates_its_folder(tmp_path: Path) -> None:
    file = tmp_path / "deep" / "er" / "chat_history"

    history = ui._history(file)

    assert isinstance(history, FileHistory)
    assert file.parent.is_dir()


def test_an_unwritable_history_location_falls_back_to_memory(tmp_path: Path) -> None:
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("a file where the data folder should be")

    assert isinstance(ui._history(blocker / "chat_history"), InMemoryHistory)
