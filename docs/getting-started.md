# Getting started

This guide takes you from a clean machine to a working chat with your tasks, then shows the other
ways to use the server. Allow about ten minutes.

## What you will end up with

![Flowchart: What you will end up with](images/getting-started-what-you-will-end-up-with.png)

Two processes: the server, which owns the database, and a client. The client is either the
**demo client** (no account needed) or the **agent chat** (needs a free NVIDIA API key).

## Prerequisites

| Need | Why | How to get it |
| --- | --- | --- |
| **git** | To clone the repository | <https://git-scm.com> |
| **uv** | Runs everything and installs Python for you | <https://docs.astral.sh/uv/getting-started/installation/> |
| **Python 3.12 or 3.13** | The supported versions | uv installs it automatically from `.python-version` |
| **An NVIDIA API key** | Only for the agent chat | Free at <https://build.nvidia.com>; see [step 3](#3-get-a-free-nvidia-key-chat-only) |
| **Docker** (optional) | Only if you want the container | <https://docs.docker.com/get-docker/> |

Check uv is installed:

```bash
uv --version
```

## 1. Get the code

```bash
git clone https://github.com/RISHII7/taskpilot_mcp.git
cd taskpilot_mcp
```

`main` holds released code. The integration branch is `dev`. To try the latest unreleased work:
`git switch dev`.

## 2. Install the dependencies

```bash
uv sync
```

This creates `.venv/` and installs the locked runtime dependencies exactly as recorded in
`uv.lock`. To also install the development tools (pytest, ruff, mypy, pre-commit), use
`uv sync --all-groups` instead. See [Development](development.md).

## 3. Get a free NVIDIA key (chat only)

Skip this step if you only want the server and the demo client.

1. Sign in at <https://build.nvidia.com> (a free developer account).
2. Open any model page (for example `nvidia/nemotron-3-ultra-550b-a55b`) and choose **Get API
   Key** / **Build with this model**.
3. Generate a key. It starts with `nvapi-`.
4. Put it in a `.env` file at the project root:

```bash
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

Edit `.env` so it contains your real key:

```dotenv
NVIDIA_API_KEY="nvapi-your-key-here"
```

`.env` is git-ignored. **Never** put the key in code, an issue, a pull request or a chat message.
If a key is ever exposed, revoke it on build.nvidia.com and create a new one.

The free tier is rate limited (about 40 requests per minute). See [Agent chat](agent-chat.md#rate-limits).

## 4. Start the server

In the first terminal:

```bash
uv run taskpilot-mcp serve
```

(`uv run python src/taskpilot_mcp/server.py` does the same thing.) FastMCP prints a banner and then serves **streamable HTTP at `http://127.0.0.1:8000/mcp`**. On
start-up the server creates the `data/` directory and the `tasks` table if they are missing, so
there is nothing to set up by hand. Leave this terminal running. To use another port, pass
`--port` to the server, and set `TASKPILOT_PORT` for the client and the chat; see
[Configuration](configuration.md#taskpilot_port).

> **Restart after code changes.** The server reads its tool list once at start-up. If you edit a
> tool, stop the server (Ctrl+C) and start it again. A client reporting `Unknown tool` almost
> always means the running server is older than the code on disk.

Where the database file lives, and how to change it, is in [Database](database.md#where-the-file-lives).

## 5. Use it

Open a second terminal in the same directory and choose one.

### Option A: the agent chat (needs the NVIDIA key)

```bash
uv run taskpilot-mcp chat
```

You get a banner with the model and the tools. Type in plain language:

```text
You > add a high priority task to record the MCP tutorial
You > what is on my list?
You > mark the tutorial task as in progress
You > /tasks
You > q
```

Each tool the model uses is printed as it happens (`-> create_task(...)`), the latest task list
appears as a table, and the answer is shown in a panel. The commands are `/tasks`, `/clear`,
`/help` and `/quit`; `q`, `exit` and Ctrl+D also leave. Everything about the chat is in
[Agent chat](agent-chat.md).

### Option B: the task table and the demo client (no key needed)

```bash
uv run taskpilot-mcp tasks               # print the tasks and exit
uv run python src/taskpilot_mcp/client.py   # a scripted tour of every tool
```

`tasks` is the quick check that the server is up. The demo client:

It lists the tools, lists the tasks, creates a task called "Record MCP Tutorial", lists again,
moves that task to `in_progress` and lists a last time. A healthy run prints the three tool names
first:

```text
create_task
list_tasks
update_task_status
```

followed by the task dictionaries after each step. This is the quickest way to confirm the server
works, because it involves no model.

### Option C: connect another MCP client

The server speaks standard MCP, so any MCP-aware tool can use it. The repository ships a
project-scoped [`.mcp.json`](../.mcp.json):

```json
{
    "mcpServers": {
        "taskpilot-mcp": {
            "type": "http",
            "url": "http://127.0.0.1:8000/mcp"
        }
    }
}
```

Start the server (step 4), then open the project in Claude Code. It offers to enable the
`taskpilot-mcp` server; accepting it gives you `create_task`, `list_tasks` and
`update_task_status` as tools. For any other client, point it at the URL above using the
"streamable HTTP" transport. Details and Python examples are in [MCP server and tools](mcp-server.md).

## 6. Check that it worked

| Check | Expected |
| --- | --- |
| `uv run taskpilot-mcp tasks` | A table of your tasks, or `No tasks yet.`; an error line means the server is not running |
| `uv run python src/taskpilot_mcp/client.py` | Prints the three tool names, then task data; ends without an error |
| Chat command `/tasks` | A table of your tasks, or `No tasks yet.` |
| `data/tasks.db` exists | The server created it on first start |

If something differs, [Troubleshooting](troubleshooting.md) lists the common causes.

## Optional: run the tests

```bash
uv sync --all-groups
uv run pytest
```

402 tests run in a few seconds and need no key and no network. They use a temporary database, so
your real tasks are never touched. See [Testing](testing.md).

## Optional: Docker

The repository builds a small non-root image; see [Docker](docker.md).

## Windows notes

- Use PowerShell or Git Bash. Replace `cp` with `Copy-Item` in PowerShell.
- The chat prints box-drawing characters. A modern terminal (Windows Terminal) draws them. On a
  console or a pipe that cannot encode them, rich falls back to ASCII boxes and the chat replaces
  characters it cannot print with `?` instead of crashing. Setting `PYTHONUTF8=1` gives you full
  Unicode when you redirect output.
- If `uv run` cannot find Python, run `uv python install 3.12` once.

## Where to go next

- Learn how the agent decides what to do: [Agent chat](agent-chat.md)
- Change where tasks are stored or the model used: [Configuration](configuration.md)
- See the whole design: [Architecture](architecture.md)
- Change the code: [Development](development.md)
