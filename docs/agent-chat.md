# Agent chat

The AI side of TaskPilot: a LangChain agent that connects to the MCP server, hands its tools to a
free NVIDIA-hosted language model, and lets you manage your tasks in plain language. The code is
[`langchain_client.py`](../src/taskpilot_mcp/langchain_client.py); the look and the input line are
in [`ui.py`](../src/taskpilot_mcp/ui.py) ([Terminal UI](terminal-ui.md)).

## Contents

- [Running it](#running-it)
- [What you can ask](#what-you-can-ask)
- [Slash commands](#slash-commands)
- [How an answer is produced](#how-an-answer-is-produced)
- [Conversation memory](#conversation-memory)
- [The model](#the-model)
- [Rate limits](#rate-limits)
- [Errors and what you will see](#errors-and-what-you-will-see)
- [The one-shot demo](#the-one-shot-demo)
- [Using the pieces from code](#using-the-pieces-from-code)
- [Tips for better results](#tips-for-better-results)
- [Privacy](#privacy)

## Running it

Prerequisites: the server running ([Getting started](getting-started.md#4-start-the-server)) and
`NVIDIA_API_KEY` set ([Configuration](configuration.md#nvidia_api_key)).

```bash
uv run python src/taskpilot_mcp/langchain_client.py
# or
uv run python -m taskpilot_mcp.langchain_client
```

The chat starts by building the model. **If the key is missing it stops right there**, before it
connects to anything, with a message that says how to fix it. Then it connects to the server,
loads the tools, shows the banner and waits for you.

## What you can ask

Anything the three tools can do, in any phrasing. The model works out which tools to call.

| You type | What happens |
| --- | --- |
| `add a high priority task to record the MCP tutorial` | `create_task(title=..., priority="high", ...)` |
| `what is on my list?` | `list_tasks()`, then a table and a summary |
| `start the tutorial task` | `list_tasks()` to find the id, then `update_task_status(..., "in_progress")` |
| `mark everything with "slides" in the title as done` | `list_tasks()` and one update per matching task |
| `which tasks are still open?` | `list_tasks()`, filtered by the model |

The model can only do what the tools allow. There is no delete, and it cannot change a title.
If you ask for something unsupported it will say so (or try something close; read the tool lines
to see what it actually did).

## Slash commands

Lines that start with `/` are handled by the chat itself. They do **not** go to the model.

| Command | Effect |
| --- | --- |
| `/tasks` | Show your tasks as a table, read straight through the server's `list_tasks` tool. No model call, so it is instant and uses no API quota |
| `/clear` | Start a new conversation: the model forgets everything said so far, the screen is cleared and the banner is shown again |
| `/help` | List the commands |
| `/quit` | Leave the chat |

Also leaving: `q`, `quit`, `exit`, `/q`, `/exit`, Ctrl+D, Ctrl+C. Commands and quit words are
case-insensitive (`/TASKS` works). An unknown command prints a hint and does nothing else. An
empty line is ignored.

## How an answer is produced

![Flowchart: How an answer is produced](images/agent-chat-how-an-answer-is-produced.png)

Step by step, for "mark the tutorial task as in progress":

1. The model sees the system prompt, your message, and the three tool schemas. It answers with a
   **tool call**, `list_tasks()`, because it does not know the id.
2. You see `  -> list_tasks()` immediately; the spinner reads *Running list_tasks...*.
3. The agent calls the MCP tool and gives the result to the model.
4. The model calls `update_task_status(task_id=..., status="in_progress")`. You see that line too.
5. The tool result goes back; the model replies in words with no tool call. That is the answer.
6. The chat prints the **latest** task table from the turn, then the answer in a green panel.

The model's own step-by-step reasoning ("thinking") is enabled but is not displayed.

## Conversation memory

The agent is given an **in-memory checkpointer** and every conversation has a `thread_id`. On each
turn the whole conversation so far is sent to the model, so you can say "now mark it done" and it
knows what "it" is.

- Memory lives only in the running process: **it is gone when you quit.** (Your tasks are not;
  they are in the database.)
- `/clear` starts a new `thread_id`, which is a clean slate.
- The longer a conversation runs, the more is sent each time. If answers slow down or you hit
  rate limits, `/clear`.
- Typed lines are remembered separately, for the up-arrow key, in `data/chat_history`.

## The model

| Setting | Value | Where |
| --- | --- | --- |
| Provider | NVIDIA API catalog, `https://integrate.api.nvidia.com/v1` | `langchain-nvidia-ai-endpoints` (`ChatNVIDIA`) |
| Default model | `nvidia/nemotron-3-ultra-550b-a55b` | `DEFAULT_MODEL` |
| Override | `NVIDIA_MODEL` environment variable | [Configuration](configuration.md#nvidia_model) |
| `temperature` | `1` | `build_model()` |
| `top_p` | `0.95` | `build_model()` |
| `max_completion_tokens` | `16384` | `build_model()` |
| Thinking | enabled, via `chat_template_kwargs={"enable_thinking": True}` | `build_model()` |
| System prompt | `you are a helpful task management assistant` | `SYSTEM_PROMPT` |

Building the model makes **no network request**; the first request happens when you send your
first message.

**Choosing another model.** Set `NVIDIA_MODEL` to any chat model id from
<https://build.nvidia.com/models>, **provided it supports tool calling**. Models the installed
library does not know yet (for example `z-ai/glm-5.3-flash` or `mistralai/mistral-large-4-1t-a52b`)
print a harmless "type is unknown" warning when the chat starts. Only the default model has been
verified end to end with this project; check any other model's page for tool-calling support.

## Rate limits

The free NVIDIA tier allows roughly **40 requests per minute**. The important thing is that
**every model call is a request**, including each step of a tool loop:

| Your message | Model requests |
| --- | --- |
| `hello` (no tools) | 1 |
| `what is on my list?` | 2 (call `list_tasks`, then answer) |
| `mark the tutorial as done` | 3 (list, update, answer), often 4 if it re-lists to verify |

So ordinary use stays well within the limit, but a long scripted loop or a very chatty
conversation can reach it. When it does, the chat shows an error panel containing the 429 and a
hint, **and keeps running**. Wait a moment and ask again. `/tasks` never counts, because it makes
no model call.

## Errors and what you will see

| You see | Meaning | What to do |
| --- | --- | --- |
| `NVIDIA_API_KEY is not set...` and the chat exits | No key in the environment or `.env` | Add it ([Getting started](getting-started.md#3-get-a-free-nvidia-key-chat-only)) |
| A connection error at start-up | The MCP server is not running | Start it |
| Red **Something went wrong** panel with `429` | Rate limit | Wait; try again |
| Red panel with another message | Network or API problem | Read the text; the chat is still alive |
| `The model returned no answer.` | The model finished without any text | Rephrase, or `/clear` |
| `Could not read the task list...` after `/tasks` | The server's `list_tasks` is missing or returned something unexpected | Restart the server |
| `Unknown command '/x'` | Not a command | `/help` |

More in [Troubleshooting](troubleshooting.md).

## The one-shot demo

`main()` is a scripted, non-interactive run: it shows the banner and the tools, then asks the model
a fixed question (`DEMO_REQUEST`: *find the task titled 'Prepare MCP Demo Slides', change its
status to 'in_progress', retrieve the tasks again to verify, and do not create any new tasks*) and
shows the result. It is used for live verification, and can be run from code:

```bash
uv run python -c "import asyncio; from taskpilot_mcp import langchain_client as c; asyncio.run(c.main())"
```

It needs a task titled exactly that to exist, otherwise the model will say it cannot find it.

## Using the pieces from code

The functions are importable and are what the tests use:

| Name | Purpose |
| --- | --- |
| `build_model()` | Returns the configured `ChatNVIDIA`; raises `RuntimeError` without a key |
| `mcp_adapter` | The shared `MCPAdapter(config.resolve_url())`, by default `http://127.0.0.1:8000/mcp`; tests replace it with an in-memory server |
| `run_turn(agent, text, config=None)` | Send one message and render the steps and the answer |
| `fetch_tasks(tools)` | Call `list_tasks` directly; returns the tasks or `None` |
| `handle_command(line, tools, banner)` | Run one slash command; returns `True` when the conversation should restart |
| `make_output_safe()` | Make printing unable to crash on characters the console cannot encode |
| `main()` / `main2()` | The one-shot demo / the interactive chat |

## Tips for better results

- **Be specific about which task** when titles are similar; the model matches on the list it
  retrieved.
- **Watch the tool lines.** They show exactly what was called and with which arguments, which is
  the quickest way to see whether the model understood you.
- **Use `/tasks` to double-check** any change. It reads from the database, not from the model.
- If the model keeps mis-calling a tool, try another model through `NVIDIA_MODEL`.

## Privacy

Your messages, the tool calls, and the **task data returned by the tools** are sent to NVIDIA's
API so the model can read them. The server and the database file stay on your machine. Do not put
anything in tasks that you would not want to send to a third-party model provider. See
[Security](security.md).
