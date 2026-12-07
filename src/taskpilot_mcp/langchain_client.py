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

load_dotenv()

DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
SYSTEM_PROMPT = "you are a helpful task management assistant"

mcp_adapter = MCPAdapter("http://127.0.0.1:8000/mcp")


def build_model() -> ChatNVIDIA:
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        msg = (
            "NVIDIA_API_KEY is not set. Create a free key at https://build.nvidia.com and add "
            "NVIDIA_API_KEY=nvapi-... to your .env file."
        )
        raise RuntimeError(msg)

    return ChatNVIDIA(
        model=os.environ.get("NVIDIA_MODEL", "").strip() or DEFAULT_MODEL,
        api_key=api_key,
        temperature=1,
        top_p=0.95,
        max_completion_tokens=16384,
        model_kwargs={"chat_template_kwargs": {"enable_thinking": True}},
    )


def make_output_safe() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")


async def main() -> None:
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

        # tool inspection

        for message in result["messages"]:
            for tool_call in getattr(message, "tool_calls", []):
                print("Tool called:", tool_call["name"])  # noqa: T201
                print("Arguments:", tool_call["args"])  # noqa: T201

        print(result["messages"][-1].content)  # noqa: T201


async def main2() -> None:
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
