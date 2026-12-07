"""LangChain agent that manages tasks through the TaskPilot MCP server.

The agent connects to the MCP server, loads its tools (``create_task``, ``list_tasks``,
``update_task_status``) and lets a language model decide which to call. The model is a free
NVIDIA-hosted one, reached through the LangChain ``ChatNVIDIA`` integration.

Run it with the server already started (``uv run python src/taskpilot_mcp/server.py``)::

    uv run python src/taskpilot_mcp/langchain_client.py

In the chat, type a question in plain language, or a slash command: ``/tasks`` (show the tasks,
no model call), ``/clear`` (new conversation), ``/help`` and ``/quit``. The look and the input
line live in :mod:`taskpilot_mcp.ui`.

Configuration comes from the environment, or from a ``.env`` file in the project root:

* ``NVIDIA_API_KEY`` (required): a free key from https://build.nvidia.com (it starts with
  ``nvapi-``). Keep it in ``.env``, which git ignores; never put it in code.
* ``NVIDIA_MODEL`` (optional): any chat model id from the NVIDIA catalog, for example
  ``z-ai/glm-5.3-flash``. Defaults to :data:`DEFAULT_MODEL`. Models that the installed
  ``langchain-nvidia-ai-endpoints`` does not know yet print a harmless "type is unknown"
  warning when the agent starts.
* ``TASKPILOT_URL`` (optional): the MCP server's URL; defaults to ``http://127.0.0.1:8000/mcp``,
  or to the address built from ``TASKPILOT_HOST`` and ``TASKPILOT_PORT``. See
  :mod:`taskpilot_mcp.config`.

The free tier allows roughly 40 requests per minute, and every tool call is a separate request.
"""

import asyncio
import io
import os
import sys
from collections.abc import Sequence
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langgraph.checkpoint.memory import InMemorySaver

from taskpilot_mcp import config, database, ui

# Read NVIDIA_API_KEY (and NVIDIA_MODEL) from .env into the environment, if the file exists.
load_dotenv()

#: NVIDIA's flagship model: 1M-token context, with tool calling documented for agents.
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
SYSTEM_PROMPT = "you are a helpful task management assistant"

#: The question the one-shot demo (:func:`main`) asks.
DEMO_REQUEST = (
    "Find the task titled 'Prepare MCP Demo Slides' in my database "
    "and change its status to 'in_progress'. "
    "Then retrieve the tasks again to verify the change. "
    "Do not create any new tasks."
)

#: File, inside the data directory, where the chat keeps the lines you typed.
HISTORY_FILE_NAME = "chat_history"

# One adapter shared by both flows. The connection is opened and closed by the
# ``async with mcp_adapter`` blocks below; the tests replace this with an in-memory server.
mcp_adapter = MCPAdapter(config.resolve_url())


def build_model() -> ChatNVIDIA:
    """Create the NVIDIA chat model the agent talks to.

    Returns:
        A ``ChatNVIDIA`` client for ``NVIDIA_MODEL`` (default :data:`DEFAULT_MODEL`).

    Raises:
        RuntimeError: If ``NVIDIA_API_KEY`` is missing or blank. Checking here gives a clear
            message instead of an authentication error from deep inside the library.
    """
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        msg = (
            "NVIDIA_API_KEY is not set. Create a free key at https://build.nvidia.com and add "
            "NVIDIA_API_KEY=nvapi-... to your .env file."
        )
        raise RuntimeError(msg)

    # Building the client makes no request; the first one happens when the agent runs.
    return ChatNVIDIA(
        model=os.environ.get("NVIDIA_MODEL", "").strip() or DEFAULT_MODEL,
        api_key=api_key,
        temperature=1,
        top_p=0.95,
        # max_completion_tokens, not max_tokens: the latter is deprecated in this library.
        max_completion_tokens=16384,
        # Thinking mode lets the model reason before it picks a tool. Passed through
        # model_kwargs, the supported route (as a direct argument LangChain warns about it).
        model_kwargs={"chat_template_kwargs": {"enable_thinking": True}},
    )


def make_output_safe() -> None:
    """Make printing unable to crash on a character the console cannot encode.

    The model likes to answer with symbols such as a check mark. A Windows console or a pipe
    that uses cp1252 raises ``UnicodeEncodeError`` on those, which would end the run after the
    model had already done its work. Unencodable characters are printed as ``?`` instead.
    """
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")


def _model_name(model: object) -> str:
    return str(getattr(model, "model", type(model).__name__))


def _new_thread() -> RunnableConfig:
    """A fresh conversation: the checkpointer keys the agent's memory by ``thread_id``."""
    return {"configurable": {"thread_id": str(uuid4())}}


async def run_turn(agent: Any, text: str, config: RunnableConfig | None = None) -> None:
    """Send one message to the agent and show what happens, as it happens.

    The agent's steps are streamed: each tool call is printed the moment the model decides on
    it (the spinner names the tool that is running), a task table follows if ``list_tasks`` ran,
    and the final answer is shown last as Markdown.

    Args:
        agent: The compiled agent from ``create_agent``.
        text: The user's message.
        config: Carries the ``thread_id`` that selects the conversation (``None`` for one-shot).
    """
    tasks: list[dict[str, Any]] | None = None
    final = ""

    with ui.thinking() as spinner:
        async for chunk in agent.astream(
            {"messages": [HumanMessage(content=text)]}, config=config, stream_mode="updates"
        ):
            for update in chunk.values():
                # Some graph nodes report no update at all (None); skip those.
                for message in (update or {}).get("messages", []):
                    if isinstance(message, AIMessage):
                        for call in message.tool_calls:
                            ui.tool_call_line(call["name"], call["args"])
                            spinner.update(f"Running {call['name']}...")
                        if not message.tool_calls:
                            final = message.text
                    elif isinstance(message, ToolMessage):
                        if message.name == "list_tasks":
                            listed = ui.tasks_from_tool_content(message.content)
                            if listed is not None:  # an empty list is a real answer too
                                tasks = listed
                        spinner.update("Thinking...")

    if tasks is not None:
        ui.show_tasks(tasks)
    ui.answer(final or "The model returned no answer.")


async def fetch_tasks(tools: Sequence[BaseTool]) -> list[dict[str, Any]] | None:
    """Call the ``list_tasks`` tool directly, without involving the model.

    Returns:
        The tasks, or ``None`` if the server has no such tool or returned something else.
    """
    tool = next((t for t in tools if t.name == "list_tasks"), None)
    if tool is None:
        return None
    reply = await tool.ainvoke(
        {"type": "tool_call", "name": "list_tasks", "args": {}, "id": "slash-tasks"}
    )
    return ui.tasks_from_tool_content(reply.content)


async def handle_command(line: str, tools: Sequence[BaseTool], banner: Any) -> bool:
    """Run one slash command.

    Args:
        line: The normalised line, starting with ``/``.
        tools: The MCP tools, used by ``/tasks``.
        banner: Callable that reprints the welcome banner (used after ``/clear``).

    Returns:
        ``True`` if the conversation should start over (``/clear``), otherwise ``False``.
    """
    command = line.split(maxsplit=1)[0]
    if command == "/help":
        ui.help_panel()
    elif command == "/tasks":
        tasks = await fetch_tasks(tools)
        if tasks is None:
            ui.error(
                "Could not read the task list: the server's list_tasks tool is missing or "
                "returned something unexpected."
            )
        else:
            ui.show_tasks(tasks)
    elif command == "/clear":
        ui.console.clear()
        banner()
        ui.notice("Started a new conversation.")
        return True
    else:
        ui.unknown_command(line)
    return False


async def main() -> None:
    """One-shot demo: ask the agent to move one task to ``in_progress`` and verify it.

    Shows the welcome banner and the available tools, then the question, every tool call the
    agent makes, the task table and the agent's final answer.
    """
    # Build the model first so a missing key fails before any connection is opened.
    model = build_model()

    async with mcp_adapter:
        tools = await mcp_adapter.list_tools()

        ui.banner(_model_name(model), [tool.name for tool in tools])
        ui.tools_table([(tool.name, tool.description or "") for tool in tools])

        agent = create_agent(model=model, tools=tools, system_prompt=SYSTEM_PROMPT)

        ui.user_line(DEMO_REQUEST)
        await run_turn(agent, DEMO_REQUEST)


async def main2() -> None:
    """Interactive chat with the agent.

    An in-memory checkpointer keyed by a ``thread_id`` gives the agent the whole conversation on
    every turn, so follow-up questions work; ``/clear`` starts a new thread. A failing turn (a
    rate limit, a network error) is shown and the chat carries on. Typing ``q``, ``/quit``,
    Ctrl+D or Ctrl+C ends it. The memory is lost on exit; the lines you typed are kept in
    :data:`HISTORY_FILE_NAME` for the arrow keys.
    """
    model = build_model()

    async with mcp_adapter:
        tools = await mcp_adapter.list_tools()
        name = _model_name(model)

        def show_banner() -> None:
            ui.banner(name, [tool.name for tool in tools])

        show_banner()

        agent = create_agent(
            model=model,
            tools=tools,
            system_prompt=SYSTEM_PROMPT,
            checkpointer=InMemorySaver(),
        )

        config = _new_thread()
        history_file = database.data_dir / HISTORY_FILE_NAME
        toolbar = f" {name}  |  /help for commands  |  Ctrl+D to quit "

        while True:
            try:
                line = ui.normalise(await ui.read_line(history_file=history_file, toolbar=toolbar))
            except (EOFError, KeyboardInterrupt):
                break

            if not line:
                continue
            if ui.is_quit(line):
                break

            try:
                if ui.is_command(line):
                    if await handle_command(line, tools, show_banner):
                        config = _new_thread()
                else:
                    await run_turn(agent, line, config)
            except Exception as error:  # one failed turn must not end the chat
                ui.error(str(error))

        ui.goodbye()


if __name__ == "__main__":
    make_output_safe()
    try:
        asyncio.run(main2())
    except KeyboardInterrupt:
        ui.goodbye()
