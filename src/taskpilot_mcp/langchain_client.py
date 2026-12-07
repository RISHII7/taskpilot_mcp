"""LangChain agent that manages tasks through the TaskPilot MCP server.

The agent connects to the MCP server, loads its tools (``create_task``, ``list_tasks``,
``update_task_status``) and lets a language model decide which to call. The model is a free
NVIDIA-hosted one, reached through the LangChain ``ChatNVIDIA`` integration.

Run it with the server already started (``uv run python src/taskpilot_mcp/server.py``)::

    uv run python src/taskpilot_mcp/langchain_client.py

Configuration comes from the environment, or from a ``.env`` file in the project root:

* ``NVIDIA_API_KEY`` (required): a free key from https://build.nvidia.com (it starts with
  ``nvapi-``). Keep it in ``.env``, which git ignores; never put it in code.
* ``NVIDIA_MODEL`` (optional): any chat model id from the NVIDIA catalog, for example
  ``z-ai/glm-5.3-flash``. Defaults to :data:`DEFAULT_MODEL`. Models that the installed
  ``langchain-nvidia-ai-endpoints`` does not know yet print a harmless "type is unknown"
  warning when the agent starts.

The free tier allows roughly 40 requests per minute, and every tool call is a separate request.
"""

import asyncio
import io
import os
import sys
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langgraph.checkpoint.memory import InMemorySaver

# Read NVIDIA_API_KEY (and NVIDIA_MODEL) from .env into the environment, if the file exists.
load_dotenv()

#: NVIDIA's flagship model: 1M-token context, with tool calling documented for agents.
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
SYSTEM_PROMPT = "you are a helpful task management assistant"

# One adapter shared by both flows. The connection is opened and closed by the
# ``async with mcp_adapter`` blocks below; the tests replace this with an in-memory server.
mcp_adapter = MCPAdapter("http://127.0.0.1:8000/mcp")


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
    """Make ``print`` unable to crash on a character the console cannot encode.

    The model likes to answer with symbols such as a check mark. A Windows console or a pipe
    that uses cp1252 raises ``UnicodeEncodeError`` on those, which would end the run after the
    model had already done its work. Unencodable characters are printed as ``?`` instead.
    """
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")


async def main() -> None:
    """One-shot demo: ask the agent to move one task to ``in_progress`` and verify it.

    Prints the available tools, every tool call the agent made (name and arguments) and the
    agent's final answer.
    """
    # Build the model first so a missing key fails before any connection is opened.
    model = build_model()

    async with mcp_adapter:
        tools = await mcp_adapter.list_tools()

        for tool in tools:
            print(f"tool's name: {tool.name} tool's description: {tool.description}")  # noqa: T201

        agent = create_agent(model=model, tools=tools, system_prompt=SYSTEM_PROMPT)

        result = await agent.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content="Find the task titled 'Prepare MCP Demo Slides' in my database "
                        "and change its status to 'in_progress'. "
                        "Then retrieve the tasks again to verify the change. "
                        "Do not create any new tasks."
                    )
                ]
            }
        )

        # Tool inspection: show which tools the model chose, and with what arguments.
        for message in result["messages"]:
            for tool_call in getattr(message, "tool_calls", []):
                print("Tool called:", tool_call["name"])  # noqa: T201
                print("Arguments:", tool_call["args"])  # noqa: T201

        print(result["messages"][-1].content)  # noqa: T201


async def main2() -> None:
    """Interactive chat with the agent; type ``q`` to quit.

    An in-memory checkpointer keyed by a fresh ``thread_id`` gives the agent the whole
    conversation on every turn, so follow-up questions work. The memory is lost on exit.
    """
    model = build_model()

    async with mcp_adapter:
        tools = await mcp_adapter.list_tools()

        agent = create_agent(
            model=model,
            tools=tools,
            system_prompt=SYSTEM_PROMPT,
            checkpointer=InMemorySaver(),
        )

        config: RunnableConfig = {"configurable": {"thread_id": str(uuid4())}}
        human_question = "can you please help me"

        while human_question != "q":
            result = await agent.ainvoke(
                {"messages": [HumanMessage(content=human_question)]}, config=config
            )

            print(result["messages"][-1].text)  # noqa: T201

            # input() blocks, so run it in a worker thread to keep the event loop free.
            human_question = await asyncio.to_thread(
                input, "please ask your question or type q to exit:\n"
            )


if __name__ == "__main__":
    make_output_safe()
    asyncio.run(main2())
