"""Tests for the LangChain agent client.

The real agent loop and the real MCP tools run in memory (``MCPAdapter(server.mcp)``) on a
temporary database. The language model is replaced by a scripted stand-in, so no API key and no
network are needed; what the *real* NVIDIA model does is checked by hand and recorded in the PR.
"""

import asyncio
import builtins
import io
import runpy
import socket
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastmcp.client.transports import StreamableHttpTransport
from langchain.mcp import MCPAdapter
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from pydantic import Field

from taskpilot_mcp import database, server
from taskpilot_mcp import langchain_client as agent

KEY = "nvapi-test-key-not-real"


class ScriptedChatModel(BaseChatModel):
    """A chat model that replays a fixed script and records what it was shown."""

    script: list[AIMessage]
    cursor: int = 0
    seen: list[list[BaseMessage]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(
        self, tools: Sequence[Any], **kwargs: Any
    ) -> Runnable[LanguageModelInput, AIMessage]:
        return self  # the scripted replies already contain their tool calls

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        assert self.cursor < len(self.script), "the model was called more often than scripted"
        self.seen.append(list(messages))
        reply = self.script[self.cursor]
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=reply)])


def _call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


def _saved(task_id: str, title: str, status: str = "todo") -> dict[str, str]:
    task = {
        "task_id": task_id,
        "title": title,
        "description": "",
        "priority": "medium",
        "status": status,
    }
    database.save_task(task)
    return task


@pytest.fixture
def in_memory_tools(task_db: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Give the agent the real MCP tools, in process, on an empty temporary database."""
    monkeypatch.setattr(agent, "mcp_adapter", MCPAdapter(server.mcp))
    return task_db


def _use_model(monkeypatch: pytest.MonkeyPatch, *script: AIMessage) -> ScriptedChatModel:
    model = ScriptedChatModel(script=list(script))
    monkeypatch.setattr(agent, "build_model", lambda: model)
    return model


# ----------------------------------------------------------------------------- build_model


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """No NVIDIA variables from the developer's shell or .env leak into a test."""
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_MODEL", raising=False)
    return monkeypatch


def test_build_model_requires_an_api_key(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY is not set") as error:
        agent.build_model()

    message = str(error.value)
    assert "Create a free key" in message  # tells the user where to get one
    assert ".env" in message  # and where to put it


@pytest.mark.parametrize("blank", ["", " ", "   ", "\t"])
def test_build_model_treats_a_blank_key_as_missing(
    clean_env: pytest.MonkeyPatch, blank: str
) -> None:
    clean_env.setenv("NVIDIA_API_KEY", blank)

    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY is not set"):
        agent.build_model()


def test_build_model_uses_the_default_model(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("NVIDIA_API_KEY", KEY)

    model = agent.build_model()

    assert agent.DEFAULT_MODEL == "nvidia/nemotron-3-ultra-550b-a55b"
    assert model.model == agent.DEFAULT_MODEL


def test_build_model_honours_the_model_override(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("NVIDIA_API_KEY", KEY)
    clean_env.setenv("NVIDIA_MODEL", "meta/llama-3.3-70b-instruct")

    assert agent.build_model().model == "meta/llama-3.3-70b-instruct"


@pytest.mark.parametrize("blank", ["", "  "])
def test_build_model_ignores_a_blank_model_override(
    clean_env: pytest.MonkeyPatch, blank: str
) -> None:
    clean_env.setenv("NVIDIA_API_KEY", KEY)
    clean_env.setenv("NVIDIA_MODEL", blank)

    assert agent.build_model().model == agent.DEFAULT_MODEL


def test_build_model_strips_whitespace_around_the_values(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("NVIDIA_API_KEY", f"  {KEY}  ")
    clean_env.setenv("NVIDIA_MODEL", "  meta/llama-3.3-70b-instruct  ")

    assert agent.build_model().model == "meta/llama-3.3-70b-instruct"


def test_build_model_sets_the_sampling_and_thinking_options(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("NVIDIA_API_KEY", KEY)

    model = agent.build_model()

    assert model.temperature == 1
    assert model.top_p == 0.95
    assert model.max_tokens == 16384
    assert model.model_kwargs == {"chat_template_kwargs": {"enable_thinking": True}}


def test_build_model_never_opens_a_connection(
    clean_env: pytest.MonkeyPatch,
) -> None:
    """Building the model is offline; only an actual request uses the network."""
    clean_env.setenv("NVIDIA_API_KEY", KEY)

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("build_model() tried to open a network connection")

    clean_env.setattr(socket.socket, "connect", refuse)

    agent.build_model()


def test_the_api_key_does_not_appear_in_the_model_repr(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("NVIDIA_API_KEY", KEY)

    model = agent.build_model()

    assert KEY not in repr(model)
    assert KEY not in str(model)


def test_the_missing_key_error_does_not_leak_other_secrets(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OPENAI_API_KEY", "sk-should-never-be-shown")

    with pytest.raises(RuntimeError) as error:
        agent.build_model()

    assert "sk-should-never-be-shown" not in str(error.value)


def test_the_client_no_longer_references_openai() -> None:
    source = Path(agent.__file__).read_text(encoding="utf-8")

    assert "gpt-" not in source
    assert "OPENAI" not in source


def test_the_default_mcp_target_is_the_documented_server_url() -> None:
    transport = agent.mcp_adapter.client.transport  # type: ignore[union-attr]
    assert isinstance(transport, StreamableHttpTransport)
    assert transport.url == "http://127.0.0.1:8000/mcp"


# ------------------------------------------------------------------------------------ main()


async def test_main_finds_updates_and_verifies_a_task(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _saved("demo-1", "Prepare MCP Demo Slides")
    _saved("demo-2", "Write release notes")
    model = _use_model(
        monkeypatch,
        _call("list_tasks", {}, "c1"),
        _call("update_task_status", {"task_id": "demo-1", "status": "in_progress"}, "c2"),
        _call("list_tasks", {}, "c3"),
        AIMessage(content="Done: 'Prepare MCP Demo Slides' is now in_progress."),
    )

    await agent.main()

    by_id = {t["task_id"]: t["status"] for t in database.get_all_tasks()}
    assert by_id == {"demo-1": "in_progress", "demo-2": "todo"}  # only the target changed
    assert model.cursor == 4
    out = capsys.readouterr().out
    assert "Done: 'Prepare MCP Demo Slides' is now in_progress." in out


async def test_main_prints_the_tools_and_every_tool_call(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _saved("demo-1", "Prepare MCP Demo Slides")
    _use_model(
        monkeypatch,
        _call("list_tasks", {}, "c1"),
        _call("update_task_status", {"task_id": "demo-1", "status": "done"}, "c2"),
        AIMessage(content="ok"),
    )

    await agent.main()

    out = capsys.readouterr().out
    for tool in ("create_task", "list_tasks", "update_task_status"):
        assert f"tool's name: {tool}" in out
    assert "Tool called: list_tasks" in out
    assert "Tool called: update_task_status" in out
    assert "{'task_id': 'demo-1', 'status': 'done'}" in out


async def test_main_gives_the_model_the_system_prompt_and_the_request(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _use_model(monkeypatch, AIMessage(content="nothing to do"))

    await agent.main()

    first_call = model.seen[0]
    assert isinstance(first_call[0], SystemMessage)
    assert first_call[0].content == agent.SYSTEM_PROMPT
    request = next(m for m in first_call if isinstance(m, HumanMessage))
    assert "Prepare MCP Demo Slides" in str(request.content)
    assert "Do not create any new tasks" in str(request.content)


async def test_main_feeds_tool_results_back_to_the_model(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _saved("demo-1", "Prepare MCP Demo Slides")
    model = _use_model(monkeypatch, _call("list_tasks", {}, "c1"), AIMessage(content="seen"))

    await agent.main()

    last = model.seen[1][-1]
    assert isinstance(last, ToolMessage)
    assert "Prepare MCP Demo Slides" in str(last.content)


async def test_main_survives_a_model_that_sends_an_invalid_status(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The Literal on the tool rejects 'in progress'; the model sees the error and can recover."""
    _saved("demo-1", "Prepare MCP Demo Slides")
    model = _use_model(
        monkeypatch,
        _call("update_task_status", {"task_id": "demo-1", "status": "in progress"}, "c1"),
        _call("update_task_status", {"task_id": "demo-1", "status": "in_progress"}, "c2"),
        AIMessage(content="fixed"),
    )

    await agent.main()

    assert database.get_all_tasks()[0]["status"] == "in_progress"
    rejection = model.seen[1][-1]
    assert isinstance(rejection, ToolMessage)
    assert "status" in str(rejection.content)


async def test_main_reports_an_unknown_task_without_changing_anything(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved = _saved("demo-1", "Something else")
    model = _use_model(
        monkeypatch,
        _call("update_task_status", {"task_id": "ghost", "status": "done"}, "c1"),
        AIMessage(content="no such task"),
    )

    await agent.main()

    assert database.get_all_tasks() == [saved]
    assert "does not exist" in str(model.seen[1][-1].content)


async def test_main_fails_fast_without_a_key_before_connecting(
    clean_env: pytest.MonkeyPatch,
) -> None:
    class NeverEntered:
        async def __aenter__(self) -> None:
            raise AssertionError("connected to the MCP server before checking the API key")

        async def __aexit__(self, *exc: object) -> None:
            return None

    clean_env.setattr(agent, "mcp_adapter", NeverEntered())

    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY is not set"):
        await agent.main()


# ----------------------------------------------------------------------------------- main2()


def _type_answers(monkeypatch: pytest.MonkeyPatch, *answers: str) -> list[str]:
    """Feed ``input()`` from a list and record the prompts it was given."""
    pending = list(answers)
    prompts: list[str] = []

    def fake_input(prompt: str = "") -> str:
        prompts.append(prompt)
        return pending.pop(0)

    monkeypatch.setattr(builtins, "input", fake_input)
    return prompts


async def test_main2_answers_then_exits_on_q(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    model = _use_model(monkeypatch, AIMessage(content="Sure, what do you need?"))
    prompts = _type_answers(monkeypatch, "q")

    await agent.main2()

    assert model.cursor == 1  # "q" ends the loop without another model call
    assert "Sure, what do you need?" in capsys.readouterr().out
    assert prompts == ["please ask your question or type q to exit:\n"]


async def test_main2_runs_a_conversation_that_uses_the_tools(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _saved("t1", "Buy milk")
    _saved("t2", "Call Ana", status="done")
    _use_model(
        monkeypatch,
        AIMessage(content="Sure, what do you need?"),
        _call("list_tasks", {}, "c1"),
        AIMessage(content="You have 2 tasks: Buy milk and Call Ana."),
        _call("update_task_status", {"task_id": "t1", "status": "done"}, "c2"),
        AIMessage(content="Marked 'Buy milk' as done."),
    )
    _type_answers(monkeypatch, "what tasks do I have?", "mark Buy milk as done", "q")

    await agent.main2()

    out = capsys.readouterr().out
    assert "You have 2 tasks: Buy milk and Call Ana." in out
    assert "Marked 'Buy milk' as done." in out
    assert {t["task_id"]: t["status"] for t in database.get_all_tasks()} == {
        "t1": "done",
        "t2": "done",
    }


async def test_main2_remembers_the_conversation(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The checkpointer carries earlier turns into later model calls."""
    model = _use_model(
        monkeypatch,
        AIMessage(content="first answer"),
        AIMessage(content="second answer"),
    )
    _type_answers(monkeypatch, "my favourite colour is green", "q")

    await agent.main2()

    second_call = [str(m.content) for m in model.seen[1]]
    assert "can you please help me" in second_call  # the opening question
    assert "first answer" in second_call  # the model's own earlier reply
    assert "my favourite colour is green" in second_call


async def test_main2_gives_the_model_the_system_prompt(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = _use_model(monkeypatch, AIMessage(content="hello"))
    _type_answers(monkeypatch, "q")

    await agent.main2()

    assert isinstance(model.seen[0][0], SystemMessage)
    assert model.seen[0][0].content == agent.SYSTEM_PROMPT


async def test_main2_does_not_block_the_event_loop_while_waiting_for_input(
    in_memory_tools: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """input() runs in a worker thread, so other coroutines keep running while it waits."""
    _use_model(monkeypatch, AIMessage(content="hello"))
    release = asyncio.Event()
    ticks = 0

    ticks_during_input: list[int] = []

    def slow_input(prompt: str = "") -> str:
        # Count only the ticks that happen *while this call waits*. In a worker thread the loop
        # keeps ticking, so this returns almost at once. If input() ever ran on the loop thread
        # the ticker would starve; the 2 s limit makes that a clean assertion failure below
        # instead of a hang.
        start = ticks
        deadline = time.monotonic() + 2
        while ticks - start < 3 and time.monotonic() < deadline:
            time.sleep(0.01)
        ticks_during_input.append(ticks - start)
        return "q"

    monkeypatch.setattr(builtins, "input", slow_input)

    async def ticker() -> None:
        nonlocal ticks
        while not release.is_set():
            ticks += 1
            await asyncio.sleep(0.005)

    ticker_task = asyncio.create_task(ticker())
    try:
        await agent.main2()
    finally:
        release.set()
        await ticker_task

    assert ticks_during_input
    assert ticks_during_input[0] >= 3


async def test_main2_fails_fast_without_a_key(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setattr(agent, "mcp_adapter", object())

    with pytest.raises(RuntimeError, match="NVIDIA_API_KEY is not set"):
        await agent.main2()


# --------------------------------------------------------------------------- make_output_safe


def test_a_strict_console_crashes_on_a_check_mark() -> None:
    """The failure make_output_safe() prevents: cp1252 cannot encode U+2713."""
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")

    with pytest.raises(UnicodeEncodeError):
        console.write("✓")


def test_make_output_safe_replaces_characters_the_console_cannot_encode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buffer = io.BytesIO()
    # newline="\n" stops Windows turning "\n" into "\r\n", so the bytes match on every platform.
    console = io.TextIOWrapper(buffer, encoding="cp1252", newline="\n")
    monkeypatch.setattr(sys, "stdout", console)

    agent.make_output_safe()
    print("done ✓")
    console.flush()

    assert buffer.getvalue() == b"done ?\n"


def test_make_output_safe_keeps_the_console_encoding(monkeypatch: pytest.MonkeyPatch) -> None:
    console = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    monkeypatch.setattr(sys, "stdout", console)

    agent.make_output_safe()

    assert console.encoding == "utf-8"
    assert console.errors == "replace"


def test_make_output_safe_ignores_a_stdout_it_cannot_reconfigure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "stdout", io.StringIO())

    agent.make_output_safe()  # must not raise


# ------------------------------------------------------------------------------- __main__


def test_running_the_file_starts_the_chat_with_safe_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ran: list[str] = []

    def fake_run(coroutine: Any) -> None:
        ran.append(coroutine.__qualname__)
        coroutine.close()  # never awaited here; close it to avoid a "never awaited" warning

    monkeypatch.setattr(asyncio, "run", fake_run)
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")  # strict, like a Windows pipe
    monkeypatch.setattr(sys, "stdout", console)

    runpy.run_path(agent.__file__, run_name="__main__")

    assert ran == ["main2"]
    assert console.errors == "replace"  # make_output_safe() ran before the chat started
