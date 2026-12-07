# Architecture

How TaskPilot MCP is put together, how a request travels through it, and why it is built this way.

## Contents

- [The idea in one paragraph](#the-idea-in-one-paragraph)
- [System context](#system-context)
- [Components](#components)
- [Layers and dependency rules](#layers-and-dependency-rules)
- [Runtime flows](#runtime-flows)
- [State of the chat](#state-of-the-chat)
- [Data model](#data-model)
- [Error handling](#error-handling)
- [Concurrency and process model](#concurrency-and-process-model)
- [Design decisions](#design-decisions)
- [What is deliberately not here](#what-is-deliberately-not-here)

## The idea in one paragraph

A language model is good at understanding what you mean and bad at being a database. TaskPilot
keeps those jobs apart. A small **MCP server** owns the data and exposes three precise
operations. An **agent** hands those operations to a model as tools; the model decides which to
call and in what order, but only the server can read or change a task. The same server also works
for any other MCP client, with no model involved at all.

## System context

![Flowchart: System context](images/architecture-system-context.png)

Only one arrow leaves your computer: the chat sends your conversation, and the tool results, to
the NVIDIA-hosted model. The server and the database never talk to the internet.

## Components

![Flowchart: Components](images/architecture-components.png)

Solid arrows are Python imports. Dotted arrows are network calls at run time. The clients never
import the server; they talk to it only through the protocol.

| Module | Responsibility | Depends on |
| --- | --- | --- |
| [`database.py`](../src/taskpilot_mcp/database.py) | Decide where the file lives, create the table, save, list and update tasks | standard library only |
| [`config.py`](../src/taskpilot_mcp/config.py) | Decide where the server listens and where the clients connect, from environment variables | standard library only |
| [`server.py`](../src/taskpilot_mcp/server.py) | Define the three MCP tools, validate inputs, create ids, run start-up, `run()` | `database`, `config`, `fastmcp` |
| [`client.py`](../src/taskpilot_mcp/client.py) | A scripted tour of every tool, without a model | `config`, `fastmcp` |
| [`langchain_client.py`](../src/taskpilot_mcp/langchain_client.py) | Build the model, run the agent, the chat loop and the slash commands | `config`, `database` (for the history path), `ui`, `langchain`, `langgraph`, NVIDIA integration |
| [`ui.py`](../src/taskpilot_mcp/ui.py) | Turn values into styled output and read the user's line | `rich`, `prompt_toolkit` |
| [`cli.py`](../src/taskpilot_mcp/cli.py) | The `taskpilot-mcp` command (`serve`, `chat`, `tasks`); `python -m taskpilot_mcp` runs it too | `config`, `ui`, `fastmcp`; `server` and `langchain_client` only inside the subcommand that needs them |
| [`__init__.py`](../src/taskpilot_mcp/__init__.py) | Package marker and docstring | none |

## Layers and dependency rules

![Flowchart: Layers and dependency rules](images/architecture-layers-and-dependency-rules.png)

The rules that keep the design honest, and that the tests enforce:

1. **`ui.py` knows nothing about the model or the server.** It turns values into output. This is
   why it can be tested against an in-memory console.
2. **The model is reached only through `build_model()`.** Tests replace that one function.
3. **Only `server.py` and `database.py` touch tasks.** The agent reads and writes tasks solely by
   calling MCP tools, except for the `/tasks` command, which calls the same `list_tasks` tool
   directly (still through MCP, never the database).
4. **`database.py` does not validate meaning.** It stores what it is given. Deciding that a status
   must be one of three values is the tool's job, so the rule lives in one place, at the edge.
5. **Text from outside is data, never markup.** Model output, user input and database values are
   wrapped in `rich.text.Text` or rendered as Markdown, never passed as a markup string.

## Runtime flows

### Server start-up

![Sequence diagram: Server start-up](images/architecture-server-start-up.png)

The database is prepared by FastMCP's **lifespan**, not by code under `if __name__ == "__main__"`,
so it also works for every other way of starting the server (for example `fastmcp run`).
`init_db()` is idempotent: it never changes or deletes existing tasks.

### One turn of the agent chat

![Sequence diagram: One turn of the agent chat](images/architecture-one-turn-of-the-agent-chat.png)

Things to notice:

- The loop between the agent and the model repeats until the model replies **without** a tool
  call. That reply is the answer. Each tool call is a separate request to the model API, which is
  why the free tier's rate limit matters ([Agent chat](agent-chat.md#rate-limits)).
- `run_turn` uses `stream_mode="updates"`, so each tool call is shown **the moment the model
  decides on it**, not after the whole turn.
- The table shown is the result of the **latest** `list_tasks` call in the turn. If the turn never
  listed tasks, no table appears.
- Conversation memory is keyed by a `thread_id`. The checkpointer hands the whole conversation to
  the model each turn, which is what makes follow-ups such as "now mark it done" work.

### The `/tasks` command

![Sequence diagram: The /tasks command](images/architecture-the-tasks-command.png)

### Demo client flow

The demo client opens a connection per step, calls a tool and prints the result. It creates a task,
then updates **that** task using the `task_id` returned by the server (never a hard-coded id), and
raises `RuntimeError` if the server answers with an `{"error": ...}` dictionary.

## State of the chat

![State diagram: State of the chat](images/architecture-state-of-the-chat.png)

A failing turn (rate limit, network error, a tool error) is shown in a red panel and the chat
**keeps going**. Only a missing API key stops it, and that happens before anything is connected.

## Data model

![Entity-relationship diagram: Data model](images/architecture-data-model.png)

One table, no relations. The columns, the allowed statuses and the file location are described in
[Database](database.md).

## Error handling

Errors are handled at the layer that can say something useful about them.

| Situation | Where it is caught | What happens |
| --- | --- | --- |
| Status is not `todo`, `in_progress` or `done` | MCP layer (the `Literal` becomes an enum in the schema) | The call is rejected before the function runs; the model sees the error and can retry |
| `update_task_status` with an unknown id | `database.update_task_status_in_db` | Returns `{"error": "the task_id ... does not exist"}` instead of raising, so the model gets a readable result |
| Saving a duplicate `task_id` | SQLite | `sqlite3.IntegrityError` (cannot happen through the tool, since ids are fresh UUIDs) |
| Server not running | Client | A connection error; start the server first |
| `NVIDIA_API_KEY` missing or blank | `build_model()` | `RuntimeError` with instructions, before any connection is opened |
| Model API error or rate limit (429) | `main2` loop | Shown in an error panel with a hint, and the chat continues |
| A character the console cannot encode | `make_output_safe()` | Replaced with `?` instead of crashing a finished turn |
| `list_tasks` result that cannot be read | `ui.tasks_from_tool_content` returns `None` | No table is drawn; the answer is still shown |

## Concurrency and process model

- **Two processes**: the server and one client. They share nothing but the protocol.
- **Storage**: every database function opens its own short-lived connection and closes it in a
  `finally` block, so no connection outlives a call, even after an error. SQLite itself serialises
  writers.
- **Event loop**: the chat is `async`. Reading a line must not block the loop, so off a terminal it
  runs `input()` in a worker thread, and on a terminal `prompt_toolkit` is natively async.
- **Conversation memory** is in-process (`InMemorySaver`). It is gone when the chat exits.
- **The task list is read once at start-up** by the server (FastMCP registers tools when the module
  loads), and by the agent when it connects. Restart to pick up new tools.

## Design decisions

Each row records a choice, the reason, and what it costs.

| Decision | Why | Cost or alternative |
| --- | --- | --- |
| **Expose tasks through MCP** | One interface serves the chat, scripts and any MCP-aware tool; the model never gets raw database access | A process boundary and a network hop, even locally |
| **SQLite from the standard library** | No server to run, no dependency, one file to back up, plenty for a personal task list | Not for heavy concurrent writes; no migrations framework yet |
| **Short-lived connection per call** | Impossible to leak a connection; trivial to reason about | A small open/close cost per call |
| **Server-generated UUID ids** | Unique without coordination; the model cannot invent or collide ids | Long ids; the UI shows the first 8 characters |
| **`Literal` status in the tool signature** | The schema carries an enum, so invalid values are rejected at the protocol edge and the model learns the legal values from the schema | The database layer itself accepts any string |
| **Return `{"error": ...}` for an unknown id** | A model can read and react to it; an exception becomes a generic tool failure | The caller must check for the key (the demo client does) |
| **Initialise storage in FastMCP's lifespan** | Works however the server is started | None of note |
| **Resolve the data directory once, at import** | Simple and predictable; tests redirect the two module names | Changing the variable needs a restart |
| **Default: `<project root>/data` for a checkout, `./data` when installed** | Developer-friendly default that stays correct for a package where the project root is meaningless | Two behaviours to explain; `TASKPILOT_DATA_DIR` overrides both |
| **A free NVIDIA-hosted model** | No payment needed to try the project; OpenAI-compatible tool calling | Rate limited (about 40 requests per minute); a third party sees the conversation |
| **LangChain `create_agent` with `MCPAdapter`** | A short, standard tool-calling loop that loads MCP tools directly | A fast-moving dependency (`langchain.mcp` is in beta and prints a notice) |
| **In-memory checkpointer** | Gives follow-up questions with no extra moving parts | Memory is lost on exit |
| **Stream `updates`, not the final state** | Shows each tool call as it happens, which makes the agent's behaviour visible | Slightly more code than a single `ainvoke` |
| **No placeholder first message** | The model is not asked to answer something you did not ask | None; the chat waits for you |
| **`rich` for output, `prompt_toolkit` for input** | Tables, panels, Markdown and a real input line, with graceful fallbacks | Two more dependencies |
| **Text is never parsed as markup** | A task titled `[red]oops[/]` must print as typed | Slightly more verbose rendering code |
| **Plain ASCII decoration outside boxes** | Safe on a cp1252 Windows console or a pipe | A little less pretty (`->` instead of an arrow) |
| **Tests replace only the model** | The real agent loop, tools and storage are exercised; no key or network needed | A scripted model cannot catch a real model's quirks, so live behaviour is checked by hand and recorded in the PR |

## What is deliberately not here

- **Authentication and multi-user support.** The server is a local, single-user tool bound to
  `127.0.0.1`. See [Security](security.md).
- **Delete, edit-title, due dates, tags.** Three operations were enough to demonstrate the whole
  stack. They are easy to add by following [Development](development.md#adding-a-tool).
- **A web UI.** The terminal chat is the interface.

The complete list, with the reasoning, is in [Limitations and roadmap](limitations-and-roadmap.md).
