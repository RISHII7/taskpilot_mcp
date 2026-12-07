# Configuration

Everything you can change without editing code, and everything you cannot.

## At a glance

| Setting | Read by | Default | Required |
| --- | --- | --- | --- |
| [`NVIDIA_API_KEY`](#nvidia_api_key) | Agent chat | none | **Yes**, for the chat |
| [`NVIDIA_MODEL`](#nvidia_model) | Agent chat | `nvidia/nemotron-3-ultra-550b-a55b` | No |
| [`TASKPILOT_DATA_DIR`](#taskpilot_data_dir) | Server, and the chat (for its history file) | `<project root>/data`, or `./data` when installed | No |
| [`TASKPILOT_HOST`](#taskpilot_host) | Server | `FASTMCP_HOST`, else `127.0.0.1` | No |
| [`TASKPILOT_PORT`](#taskpilot_port) | Server, and the clients (to build their URL) | `8000` | No |
| [`TASKPILOT_URL`](#taskpilot_url) | Demo client and agent chat | `http://<host>:<port>/mcp` | No |
| [`FASTMCP_HOST`](#fastmcp_host) | Server (a FastMCP setting) | `127.0.0.1` | No |
| [Colour and width variables](#terminal-output) | Terminal UI (rich) | detected | No |

The demo client and the server need **no** secrets.

## How configuration is loaded

![Flowchart: How configuration is loaded](images/configuration-how-configuration-is-loaded.png)

- **The agent chat** calls `load_dotenv()` when `langchain_client` is imported. That loads a
  `.env` file into the process environment. A variable that is already set in your shell **wins**
  over the same variable in `.env`.
- **The server does not read `.env`.** Set `TASKPILOT_DATA_DIR`, `TASKPILOT_HOST` and
  `TASKPILOT_PORT` in the environment of the server process: your shell, a systemd unit, a
  container. The demo client does not read `.env` either; only the agent chat does.
- `.env` is found by searching from the module's folder upwards, so in a source checkout it is the
  `.env` in the project root. For an installed package, export the variables in your shell
  instead.
- The data directory is decided **once, when `taskpilot_mcp.database` is first imported.**
  Changing the variable afterwards has no effect on a running process; restart it.
- The address variables are read when the server starts and when a client is created, so they also
  need a restart.

## Variables

### `NVIDIA_API_KEY`

The key for NVIDIA's hosted models. Required by the agent chat.

- Create one for free at <https://build.nvidia.com>. It starts with `nvapi-`.
- Put it in `.env`:

  ```dotenv
  NVIDIA_API_KEY="nvapi-your-key-here"
  ```

- A missing or blank value stops the chat immediately, **before** any connection is opened, with
  this message:

  ```text
  NVIDIA_API_KEY is not set. Create a free key at https://build.nvidia.com and add
  NVIDIA_API_KEY=nvapi-... to your .env file.
  ```

- Surrounding whitespace is ignored.
- The key is never printed, logged or included in the model's repr.

### `NVIDIA_MODEL`

Optional. The id of the chat model, as listed at <https://build.nvidia.com/models>.

```dotenv
NVIDIA_MODEL="mistralai/mistral-large-4-1t-a52b"
```

- Default: `nvidia/nemotron-3-ultra-550b-a55b` (long context, documented tool calling).
- Choose a model that **supports tool calling**; the agent depends on it.
- A blank value is ignored (the default is used).
- A model that the installed `langchain-nvidia-ai-endpoints` does not know yet prints a harmless
  "type is unknown" warning at start-up. It still works.

### `TASKPILOT_DATA_DIR`

Optional. The directory that holds `tasks.db` (and the chat's `chat_history` file).

| Value | Result |
| --- | --- |
| unset or blank | `<project root>/data` in a source checkout; `./data` (relative to the current directory) for an installed package |
| `/var/lib/taskpilot` | that absolute path |
| `~/taskpilot-data` | `~` is expanded to your home directory |
| `my-data` | made absolute against the **current directory** at start-up |

Examples:

```bash
TASKPILOT_DATA_DIR=/var/lib/taskpilot uv run python src/taskpilot_mcp/server.py     # POSIX
$env:TASKPILOT_DATA_DIR = "D:\taskpilot-data"; uv run python src\taskpilot_mcp\server.py   # PowerShell
```

The directory is created if it does not exist. The Docker image sets this to `/data` (a volume).
Details: [Database](database.md#where-the-file-lives).

### `TASKPILOT_HOST`

Optional. The interface the **server** listens on.

| Value | Result |
| --- | --- |
| unset or blank | `FASTMCP_HOST` if that is set, otherwise `127.0.0.1` (this computer only) |
| `127.0.0.1`, `localhost` | this computer only |
| `0.0.0.0` | all interfaces, which is what a container needs |

**Use anything other than a loopback address only when you understand the risk:** the server has
no authentication ([Security](security.md)).

### `TASKPILOT_PORT`

Optional. The port the server listens on, a whole number from 1 to 65535. Default `8000`.

- The **clients** read it too: unless `TASKPILOT_URL` is set, they connect to
  `http://<host>:<port>/mcp`. Setting this one variable in both shells moves both sides.
- Anything else (`0`, `65536`, `eight`, `80.5`) stops the program at start-up with
  `TASKPILOT_PORT must be a whole number from 1 to 65535, got '...'.`
- Run two servers side by side by giving each its own port **and** its own `TASKPILOT_DATA_DIR`.

### `TASKPILOT_URL`

Optional. The full URL the **demo client and the agent chat** connect to. It must start with
`http://` or `https://`; anything else stops the program at start-up with an error that names the
variable. It is used exactly as written, so include the path (`/mcp`).

- Default: built from the host and the port, `http://127.0.0.1:8000/mcp`. A wildcard host
  (`0.0.0.0`, `::`) cannot be dialled, so the clients use `127.0.0.1` (`::1`) in that case; an
  IPv6 address is put in brackets.
- Use it when the server is on another machine or behind a proxy, for example
  `TASKPILOT_URL=https://tasks.example.com/mcp`.
- It does not change the server, and it does not change [`.mcp.json`](../.mcp.json), which is a
  fixed file for Claude Code: edit that file if you move the server.

### `FASTMCP_HOST`

Optional, and a **FastMCP** setting rather than a TaskPilot one. It still works: the server uses it
as the host when `TASKPILOT_HOST` is not set. Prefer `TASKPILOT_HOST`.

### Terminal output

The terminal UI is built on `rich`, which honours the usual variables:

| Variable | Effect |
| --- | --- |
| `NO_COLOR` | Turns colour off |
| `FORCE_COLOR` | Forces colour even when output is redirected (CI sets it) |
| `COLUMNS` | Overrides the detected terminal width |
| `PYTHONUTF8=1` | Python writes UTF-8 even to a pipe or redirect (useful on Windows) |

## Files

| File | Tracked? | Purpose |
| --- | --- | --- |
| `.env` | No (git-ignored) | Your local secrets and settings. Created from the template |
| [`.env.example`](../.env.example) | Yes | Template documenting every variable; contains no secret |
| [`.mcp.json`](../.mcp.json) | Yes | Registers the local server for MCP-aware tools such as Claude Code |
| `data/tasks.db` | No (git-ignored) | The task database |
| `data/chat_history` | No (git-ignored) | Lines you typed in the chat, for the arrow keys |
| [`pyproject.toml`](../pyproject.toml) | Yes | Packaging and all tool configuration (ruff, mypy, pytest, coverage) |
| [`.python-version`](../.python-version) | Yes | The default Python (`3.12`) for uv |
| `uv.lock` | Yes | The locked dependency set |

## Fixed in code

These are constants in the source today. Changing them means editing a file.

| Value | Where | Notes |
| --- | --- | --- |
| The URL path `/mcp` | `config.MCP_PATH` | The host, the port and the full URL are [settings](#taskpilot_host) |
| The address in `.mcp.json` | `.mcp.json` | Claude Code reads that file, not the environment; edit it if you move the server |
| Server name `MCP SERVER ACL` | `server.py` | Shown to clients |
| Model sampling | `langchain_client.build_model` | `temperature=1`, `top_p=0.95`, `max_completion_tokens=16384`, thinking enabled |
| System prompt | `langchain_client.SYSTEM_PROMPT` | `you are a helpful task management assistant` |
| History file name | `langchain_client.HISTORY_FILE_NAME` | `chat_history`, inside the data directory |
| Task id shown in tables | `ui.SHORT_ID_LENGTH` | First 8 characters of a UUID |
| Longest error shown | `ui.MAX_ERROR_LENGTH` | 500 characters, then `...` |
| Status colours | `ui.STATUS_STYLES` | `todo` yellow, `in_progress` cyan, `done` green |
| Valid statuses | `server.update_task_status` | `todo`, `in_progress`, `done` |

Making the model parameters configurable is on the [roadmap](limitations-and-roadmap.md#roadmap).

## Example setups

**Local development (defaults).** Nothing to set except `NVIDIA_API_KEY` in `.env`.

**Keep tasks outside the repository.**

```bash
export TASKPILOT_DATA_DIR=~/.local/share/taskpilot
uv run python src/taskpilot_mcp/server.py
```

Start the chat from a shell with the **same** variable if you want the chat's history file in the
same place.

**Run on another port** (set the same variable for the server and for the client or chat).

```bash
TASKPILOT_PORT=9000 uv run python src/taskpilot_mcp/server.py
TASKPILOT_PORT=9000 uv run python src/taskpilot_mcp/langchain_client.py
```

**Talk to a server on another machine.**

```bash
TASKPILOT_URL=https://tasks.example.com/mcp uv run python src/taskpilot_mcp/client.py
```

**Try a different model for one session.**

```bash
NVIDIA_MODEL="z-ai/glm-5.3-flash" uv run python src/taskpilot_mcp/langchain_client.py
```

**Throwaway database for experiments.**

```bash
TASKPILOT_DATA_DIR="$(mktemp -d)" uv run python src/taskpilot_mcp/server.py
```
