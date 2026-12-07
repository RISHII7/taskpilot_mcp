# Troubleshooting

Find your symptom, read the cause, apply the fix. If nothing here matches, see
[Still stuck?](#still-stuck) at the end.

## Contents

- [Start with this](#start-with-this)
- [Connecting to the server](#connecting-to-the-server)
- [The agent chat](#the-agent-chat)
- [Tasks and the database](#tasks-and-the-database)
- [The terminal](#the-terminal)
- [Docker](#docker)
- [Development, tests and CI](#development-tests-and-ci)
- [Still stuck?](#still-stuck)

## Start with this

![Flowchart: Start with this](images/troubleshooting-start-with-this.png)

The **demo client needs no API key and no model**, so it separates server problems from model
problems in one command.

## Connecting to the server

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Unknown tool: 'list_tasks'` (or any tool name) | The running server was started **before** the tool existed; the tool list is read once at start-up | Stop the server (Ctrl+C) and start it again |
| A connection error (for example connection refused) when a client or the chat starts | The server is not running | Start it: `uv run taskpilot-mcp serve` |
| `taskpilot-mcp: error: could not read the tasks` or `could not run the chat`, ending `Start it with: taskpilot-mcp serve` | The command could not reach the server at the URL it uses (the message names the cause) | Start the server in another terminal. If it is already running, make sure the port or `TASKPILOT_URL` match on both sides |
| `taskpilot-mcp: error: the server could not start` after a line such as `error while attempting to bind` | The port is already taken | Stop the other server, or start this one on another port: `taskpilot-mcp serve --port 8001` |
| `taskpilot-mcp: error: TASKPILOT_PORT must be a whole number from 1 to 65535` (exit code 2), or the same for `TASKPILOT_URL` or `--port` | A setting holds a value that cannot be used | Fix or unset that variable ([Configuration](configuration.md#taskpilot_port)) |
| `address already in use` or a failure to bind port 8000 when starting the server | Another process holds port 8000, often a server you forgot to stop | Find it: PowerShell `Get-NetTCPConnection -LocalPort 8000`, or `lsof -i :8000` on macOS and Linux. Stop it, or stop the old server, or start the new one on another port with `TASKPILOT_PORT` ([Configuration](configuration.md#taskpilot_port)) |
| The server runs but the client still cannot connect | The client URL does not match | The server's `TASKPILOT_PORT` and the client's `TASKPILOT_PORT` or `TASKPILOT_URL` must agree; by default both use `http://127.0.0.1:8000/mcp` (the path `/mcp` matters). See [Configuration](configuration.md#taskpilot_url) |
| Works on the same machine, not from another | By design: it binds to `127.0.0.1` unless `TASKPILOT_HOST` says otherwise | See [Security](security.md#running-the-server-safely) before changing that |
| Claude Code does not show the tools | The server is not running, or the project's `.mcp.json` server was not approved | Start the server, then approve `taskpilot-mcp` when Claude Code asks (or check `/mcp`) |

## The agent chat

| Symptom | Cause | Fix |
| --- | --- | --- |
| `NVIDIA_API_KEY is not set. Create a free key at...` and it exits | No key in the environment or `.env` | Create a key at <https://build.nvidia.com>, put `NVIDIA_API_KEY="nvapi-..."` in `.env` at the project root. Surrounding whitespace is fine; an empty value counts as missing |
| `.env` exists but the key is "not set" | You are running from a place where `.env` is not found (an installed package), or the file has a typo (`NVIDIA_KEY`) | Export the variable in your shell, or fix the name |
| An error panel with `401` or `403` / authentication failed | The key is wrong, revoked or expired | Create a new key and update `.env` |
| An error panel with `429` or a rate-limit message | Free-tier limit (about 40 requests per minute); each tool call is a request | Wait a minute and ask again. `/clear` shortens long conversations. `/tasks` costs nothing. See [Agent chat](agent-chat.md#rate-limits) |
| A warning at start-up that a model "type is unknown" | You set `NVIDIA_MODEL` to a model the installed library does not know yet | Harmless. Ignore it, or use the default |
| `LangChainBetaWarning: langchain.mcp is in beta` | LangChain marks that module beta | Harmless notice; it cannot be filtered |
| The model says it cannot find a task | The title differs from what you typed, or the task does not exist | Run `/tasks` and use the exact title, or create it first |
| The model "created a new task" instead of updating one | An ambiguous request | Be specific ("mark the task titled X as done"); watch the tool lines |
| `The model returned no answer.` | The model finished without any text | Ask again, or `/clear` |
| `Could not read the task list...` after `/tasks` | The server's `list_tasks` is missing or returned something unexpected | Restart the server; check it with the demo client |
| The chat ends at once when input comes from a script | Input ran out (end of input is the same as Ctrl+D) | Add more lines, or end your script with `q` deliberately |
| Answers get slower in a long chat | The whole conversation is sent each time | `/clear` |
| A different model behaves badly with tools | Not every model supports tool calling well | Go back to the default, or try another from build.nvidia.com that lists tool calling |

## Tasks and the database

| Symptom | Cause | Fix |
| --- | --- | --- |
| My tasks disappeared after a restart | The data directory changed: a different current directory (for an installed package it is `./data`), a different `TASKPILOT_DATA_DIR`, or a container started without a volume | Print where it is: `uv run python -c "from taskpilot_mcp import database; print(database.db_path)"`. Use the same setting each time. For Docker mount `-v taskpilot-data:/data` |
| Two terminals show different tasks | The server and the chat/client are separate processes. Only the **server** touches the database, so they agree unless you run two servers | Run one server; check `database.db_path` |
| `sqlite3.OperationalError: no such table: tasks` | Code used the database module directly before `init_db()` ran (the server runs it for you at start-up) | Call `database.init_db()` first, or use the server |
| A task shows an uncoloured or odd status (for example `to do`) | The row was written outside the tool, which restricts status to `todo`, `in_progress`, `done`. The database layer stores any text | Fix it with the tool (`update_task_status`) or SQL ([Database](database.md#inspecting-the-data)) |
| `sqlite3.IntegrityError: UNIQUE constraint failed: tasks.task_id` | Saving an id that already exists (cannot happen through the tool, since ids are fresh UUIDs) | Use a new id |
| `database is locked` | Another process is writing at that moment | Retry; avoid writing to the file by hand while the server runs |
| I want to clear everything | | Stop the server and delete `data/tasks.db` ([Database](database.md#reset)) |

## The terminal

| Symptom | Cause | Fix |
| --- | --- | --- |
| Boxes look like `+---+` and `\|` instead of lines | The console cannot draw Unicode; rich fell back to ASCII on purpose | Use Windows Terminal or another UTF-8 terminal; or set `PYTHONUTF8=1` |
| `?` where a symbol should be | The console cannot encode that character; the chat replaces it instead of crashing | Same as above |
| `UnicodeEncodeError` in your own script on Windows | A cp1252 console or pipe | `PYTHONUTF8=1`, or use `langchain_client.make_output_safe()` |
| No colours | Output is redirected, or `NO_COLOR` is set | Run in a terminal; unset `NO_COLOR`; or set `FORCE_COLOR=1` |
| Up arrow does nothing, no suggestions or completion | stdin or stdout is not a real terminal (a pipe, some IDE consoles), so the plain `input()` fallback is used | Run in a real terminal window |
| History is not kept between sessions | The data directory cannot be written, or you are not on a real terminal | Make `data/` writable; history falls back to memory for the session |
| Tables wrap or look cramped | Narrow terminal | Widen the window, or set `COLUMNS=120` |
| The spinner leaves artefacts | A terminal that does not handle live updates | Use a modern terminal |

## Docker

| Symptom | Cause | Fix |
| --- | --- | --- |
| `docker run taskpilot-mcp` seems to hang after printing server log lines | It is the server: the image runs `serve` by default and stays in the foreground | Nothing is wrong. Stop it with Ctrl+C (`--rm` removes the container), or add `--detach` to run it in the background |
| The server runs in the container but the host cannot connect | The port is not published, or a command that replaced the default (for example `serve` alone) leaves the server on `127.0.0.1` inside the container | Publish it (`-p 127.0.0.1:8000:8000`) and, if you override the command, keep `--host 0.0.0.0` |
| `unable to open database file` or a permission error on a mounted folder | The folder is not writable by uid 10001 | `chown 10001:10001` the folder, or use a named volume |
| Tasks vanish when the container is removed | No volume on `/data` | Mount one: `-v taskpilot-data:/data` |
| Pulling `ghcr.io/rishii7/taskpilot_mcp` is denied | The package is not public yet | Ask the maintainer to make it public, or build locally: `docker build -t taskpilot-mcp .` |
| `docker: error during connect` | Docker Desktop is not running | Start it |

## Development, tests and CI

| Symptom | Cause | Fix |
| --- | --- | --- |
| `pytest` fails with a warning turned into an error | `filterwarnings = ["error"]`: any warning fails the suite | Fix the cause of the warning. Scope a filter narrowly only if it truly cannot be avoided |
| Tests pass locally but fail in CI on text assertions | CI sets `FORCE_COLOR` | Tests use the `plain_console` fixture; do not assert on colour codes |
| `uv sync --locked` / CI fails on the lockfile | `uv.lock` does not match `pyproject.toml` | `uv lock`, commit `uv.lock` |
| Pre-commit blocks a commit with `don't commit to branch` | You are on `main` or `dev` | Create a branch |
| Pre-commit blocks with a message about the commit message | Not a Conventional Commit | `type: lower-case subject`, for example `fix: handle an empty list` |
| gitleaks blocks a commit | It found something that looks like a secret | Remove it. If it is a real key, revoke it first |
| `mypy` complains about a missing return type | Strict mode | Annotate the function, including `-> None` |
| The advisory macOS CI job is stuck **Queued** | Runner scarcity; it is not required, so it does not block a merge | Ignore it, or `gh run cancel <id>` then `gh run rerun <id> --failed` ([CI/CD](ci-cd.md#when-ci-misbehaves)) |
| `git checkout <file>` wiped my edits | It discards uncommitted changes | Copy the file aside before experiments; restore from the copy |
| A `PYTHONUTF8`-less script crashes writing a check mark | cp1252 console | Set `PYTHONUTF8=1` |

## Still stuck?

1. Run the demo client to separate server problems from model problems.
2. Read the **whole** message in the red panel or traceback; the first line is often generic.
3. Check [Configuration](configuration.md) for the setting involved.
4. Search the [issues](https://github.com/RISHII7/taskpilot_mcp/issues).
5. Open a [bug report](https://github.com/RISHII7/taskpilot_mcp/issues/new/choose) with: the
   version (`git describe --tags` or the release), your OS and Python version, the exact command,
   and the full output. **Remove any API key from what you paste.**

For questions that are not bugs, see [SUPPORT.md](../SUPPORT.md).
