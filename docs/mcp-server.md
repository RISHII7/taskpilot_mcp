# MCP server and tools

The reference for the server in [`server.py`](../src/taskpilot_mcp/server.py): how to start it,
the three tools with their exact schemas, what they return, how they fail, and how to call them
from your own client.

## Contents

- [Overview](#overview)
- [Running the server](#running-the-server)
- [Transport and address](#transport-and-address)
- [Tool reference](#tool-reference)
- [Results and errors](#results-and-errors)
- [Calling the tools from Python](#calling-the-tools-from-python)
- [Connecting other MCP clients](#connecting-other-mcp-clients)
- [Start-up behaviour](#start-up-behaviour)
- [Extending the server](#extending-the-server)

## Overview

| Property | Value |
| --- | --- |
| Server name | `MCP SERVER ACL` |
| Framework | [FastMCP](https://gofastmcp.com) 4.x |
| Transport | Streamable HTTP |
| Address | `http://127.0.0.1:8000/mcp` (host and port are [configurable](configuration.md#taskpilot_host)) |
| Tools | `create_task`, `list_tasks`, `update_task_status` |
| Resources and prompts | none |
| Authentication | none (local use only; see [Security](security.md)) |
| Storage | SQLite through [`database.py`](database.md) |

## Running the server

```bash
uv run taskpilot-mcp serve
# or: uv run python src/taskpilot_mcp/server.py
```

`--host` and `--port` override `TASKPILOT_HOST` and `TASKPILOT_PORT` for this run. The server stays in the foreground; stop it with Ctrl+C. Because FastMCP registers the tools when
the module is loaded, **restart the server after you add, rename or change a tool.** A client
that reports `Unknown tool` is talking to a server that is older than the code on disk.

![Flowchart: Running the server](images/mcp-server-running-the-server.png)

## Transport and address

The server uses **streamable HTTP**, the current MCP transport for HTTP servers. A client opens
a session at `http://127.0.0.1:8000/mcp`, then lists and calls tools over it.

- By default the server binds to `127.0.0.1`, so only programs on the same machine can reach it.
  [`TASKPILOT_HOST`](configuration.md#taskpilot_host) changes that; read [Security](security.md)
  first.
- The port is `8000` unless [`TASKPILOT_PORT`](configuration.md#taskpilot_port) says otherwise,
  and the path is always `/mcp`. The demo client and the chat follow the same variables, or
  [`TASKPILOT_URL`](configuration.md#taskpilot_url).
- You normally do not write HTTP by hand. Use an MCP client library (the examples below use
  FastMCP's client), because a session involves an initialisation handshake.

## Tool reference

All three tools take and return plain JSON objects whose values are strings.

### `create_task`

> Registered description: *this tool is created to create new tasks*

Creates a task, stores it, and returns it. The server generates the id and sets the status to
`todo`; the caller cannot choose either.

| Argument | Type | Required | Default | Meaning |
| --- | --- | --- | --- | --- |
| `title` | string | **yes** | | Short name of the task |
| `priority` | string | no | `"medium"` | Free-form priority label (`low`, `medium`, `high`, or anything you like) |
| `description` | string | no | `""` | Longer explanation |

**Input schema** (as published to clients):

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "title": { "type": "string", "description": "Short name of the task." },
    "priority": { "type": "string", "default": "medium" },
    "description": { "type": "string", "default": "" }
  },
  "required": ["title"]
}
```

(Descriptions of `priority` and `description` are shortened here; the live schema carries the
docstring text.)

**Returns** the stored task:

```json
{
  "task_id": "91a80774-b0f1-4add-a45e-40fb2e09aa55",
  "title": "Demo",
  "description": "",
  "priority": "high",
  "status": "todo"
}
```

Notes: there is no validation of `title` or `priority` beyond being strings. An empty title is
accepted.

### `list_tasks`

> Registered description: *this tool provide all the list of tasks that exists in our database*

Returns every stored task. There is no `ORDER BY`, so the order is whatever SQLite returns, which
in practice is the order the tasks were created. Takes no arguments.

**Input schema:** an object with no properties.

**Returns** a list of task objects. Over MCP the list is wrapped in a `result` key in the
*structured* content, and FastMCP's client unwraps it for you (`result.data` is the list):

```json
{ "result": [ { "task_id": "...", "title": "Demo", "description": "", "priority": "high", "status": "todo" } ] }
```

An empty database returns an empty list. (A client that receives it through LangChain sees **no
content blocks at all**, which the chat treats as "no tasks".)

### `update_task_status`

> Registered description: *This tool will update a specific task status based on its ID*

Changes the status of one task and returns the updated record.

| Argument | Type | Required | Allowed values |
| --- | --- | --- | --- |
| `task_id` | string | **yes** | an id from `create_task` or `list_tasks` |
| `status` | string (enum) | **yes** | `todo`, `in_progress`, `done` |

**Input schema:**

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "task_id": { "type": "string" },
    "status": { "type": "string", "enum": ["todo", "in_progress", "done"] }
  },
  "required": ["task_id", "status"]
}
```

The `enum` comes from the `Literal["todo", "in_progress", "done"]` type on the function. Because it
is part of the schema, a client (or a language model) learns the legal values from the schema
itself, and any other value is rejected before the function runs.

**Returns** the updated task (same shape as `create_task`), or an error object if the id is unknown:

```json
{ "error": "the task_id nope does not exist" }
```

## Results and errors

![Flowchart: Results and errors](images/mcp-server-results-and-errors.png)

| Situation | What the client sees |
| --- | --- |
| Missing required argument, wrong type, or a `status` outside the enum | A tool error. With FastMCP's client this raises `ToolError`; the message names the field, for example `Input should be 'todo', 'in_progress' or 'done'` |
| `update_task_status` with an id that does not exist | A **normal result** that is a dictionary with an `error` key. It is not an exception, so check for it |
| Unknown tool name | `Unknown tool: '<name>'`, usually because the server was started before the tool existed. Restart it |
| Server not running | A connection error from the client library |

The demo client shows the recommended handling: after `update_task_status` it checks
`"error" in result.data` and raises `RuntimeError` rather than silently carrying on.

## Calling the tools from Python

Install the project (`uv sync`) so `fastmcp` is available, start the server, then:

```python
import asyncio
from fastmcp import Client


async def main() -> None:
    async with Client("http://127.0.0.1:8000/mcp") as client:
        tools = await client.list_tools()
        print([tool.name for tool in tools])

        created = await client.call_tool(
            "create_task",
            {"title": "Write the docs", "priority": "high", "description": "All of them"},
        )
        task = created.data  # a dict
        print(task["task_id"], task["status"])  # status is "todo"

        updated = await client.call_tool(
            "update_task_status",
            {"task_id": task["task_id"], "status": "in_progress"},
        )
        if "error" in updated.data:  # unknown ids are reported, not raised
            raise RuntimeError(updated.data["error"])

        listing = await client.call_tool("list_tasks")
        print(listing.data)  # a list of dicts


asyncio.run(main())
```

You can also run the same calls **without starting a server**: FastMCP's client accepts the server
object itself and talks to it in memory. The test suite does exactly this.

```python
from fastmcp import Client
from taskpilot_mcp import server

async with Client(server.mcp) as client:
    ...
```

(Point `TASKPILOT_DATA_DIR` at a temporary folder first if you do not want to touch your real
tasks.)

## Connecting other MCP clients

Any client that supports the **streamable HTTP** transport can connect. The server must be
running first.

| Client | How |
| --- | --- |
| **Claude Code** | The repository's [`.mcp.json`](../.mcp.json) registers `taskpilot-mcp` for the project; open the project and approve the server. Or add it once yourself: `claude mcp add --transport http taskpilot-mcp http://127.0.0.1:8000/mcp` |
| **FastMCP client** | `Client("http://127.0.0.1:8000/mcp")`, as above |
| **LangChain** | `MCPAdapter("http://127.0.0.1:8000/mcp")`, as in [`langchain_client.py`](../src/taskpilot_mcp/langchain_client.py) |
| **MCP Inspector** | `npx @modelcontextprotocol/inspector`, choose *Streamable HTTP* and enter the URL (needs Node.js) |
| **Anything else** | Use the "streamable HTTP" or "HTTP" MCP server option and the URL `http://127.0.0.1:8000/mcp` |

## Start-up behaviour

On start the server prepares its storage through FastMCP's **lifespan** hook:

1. creates the data directory if it is missing;
2. creates the `tasks` table if it is missing (`CREATE TABLE IF NOT EXISTS`);
3. changes nothing else. **Existing tasks are never modified or deleted.**

Using the lifespan (rather than code under `if __name__ == "__main__"`) means the database is also
prepared when the server is started some other way, for example with the `fastmcp run` command.

## Extending the server

Adding a tool is a short change in `server.py` plus a test. The step-by-step recipe is in
[Development](development.md#adding-a-tool).
