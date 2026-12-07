# Limitations and roadmap

An honest list of what TaskPilot MCP v0.1.0 does **not** do or does imperfectly, followed by ideas
for what could come next. Nothing in the roadmap is a promise; it is where the gaps are.

## Contents

- [Known limitations](#known-limitations)
- [Why these are acceptable for 0.1.0](#why-these-are-acceptable-for-010)
- [Roadmap](#roadmap)
- [How a roadmap item becomes real](#how-a-roadmap-item-becomes-real)

## Known limitations

### Packaging and entry points

| Limitation | Effect | Workaround |
| --- | --- | --- |
| **The `taskpilot-mcp` console command is a placeholder.** It prints `Hello from taskpilot-mcp!` and exits | Installing the package gives no usable command | Run the server and chat as modules or scripts: `python -m taskpilot_mcp.server`, `python -m taskpilot_mcp.langchain_client` |
| **The Docker image starts the placeholder**, because its entrypoint is that command | `docker run` alone does nothing useful | Override the entrypoint ([Docker](docker.md#run-it)) |
| **Not published to PyPI.** The trusted publisher is not registered, and publishing is off | No `pip install taskpilot-mcp` | Install from a clone with `uv sync`, or use the release's wheel from GitHub |
| **Source-checkout layout assumed by the scripts** | The documented commands use `src/taskpilot_mcp/...` paths | Use the `-m` form from any directory with the package installed |

### Configuration

| Limitation | Effect |
| --- | --- |
| **Host, port and path are fixed**: `127.0.0.1`, `8000`, `/mcp` | Two servers cannot run side by side; a busy port needs a code change. Three places hold the URL (`server.py`, `client.py`, `langchain_client.py`) plus `.mcp.json` |
| **Model sampling and the system prompt are constants** | `temperature`, `top_p`, token limit and the prompt need a code edit |
| **The server does not read `.env`** | Set its variables in the environment |
| **The data directory is fixed at import time** | A change needs a restart |

### Tasks

| Limitation | Effect |
| --- | --- |
| **Only three operations**: create, list, update status | No delete, no edit of title, description or priority, no due dates, tags, search or filtering (the model filters the full list itself) |
| **No ordering control** | `list_tasks` has no `ORDER BY` |
| **The database layer accepts any status text** | Only the tool restricts it to `todo`, `in_progress`, `done`; rows written by hand can hold anything (shown uncoloured) |
| **No migrations** | Version 0.1.0 has one table; a schema change will need a documented migration step |
| **Blank titles are accepted** | There is no validation beyond type |
| **No pagination** | `list_tasks` returns every task; very large lists would be slow and expensive in tokens |

### The agent chat

| Limitation | Effect |
| --- | --- |
| **Conversation memory is in-process** | Gone when the chat exits (tasks persist, the conversation does not) |
| **Memory grows without bound within a conversation** | Long chats send more each turn; use `/clear` |
| **Depends on a third party's free tier** | About 40 requests per minute; availability and terms are NVIDIA's; the conversation and task data are sent to them |
| **Only the default model is verified end to end** | Others may lack good tool calling; the library may warn that a model is unknown |
| **`langchain.mcp` is in beta** | Prints a notice and its API may change |
| **No streaming of the answer text** | Tool calls appear live; the final answer appears whole |
| **The model's reasoning is not shown** | Thinking is enabled but hidden |
| **The one-shot `main()` has no command-line entry** | Run it from Python; it needs a task named *Prepare MCP Demo Slides* |

### Security

| Limitation | Effect |
| --- | --- |
| **No authentication and no TLS** | Safe only on `127.0.0.1`; see [Security](security.md) |
| **Prompt injection through task text is possible** | Mitigated by a small tool surface and visible calls, not eliminated |
| **No Host/Origin request validation configured** | A browser on the same machine is not blocked at the HTTP layer by TaskPilot |

### Quality and tooling

| Limitation | Effect |
| --- | --- |
| **The real model and a real terminal are not in the automated tests** | Checked by hand ([Testing](testing.md#what-the-tests-do-not-cover)) |
| **The server-in-a-container recipe is not exercised by CI** | CI builds the image and runs its default command only |
| **Path labels for the agent are stale.** The labeler's `area: agent` and `area: tools` patterns look for `agent*` and `tools/**`, but the code is in `langchain_client.py` and `server.py` | Add those labels by hand, or update `.github/labeler.yml` |
| **Diagrams are images** | Editing one means redrawing it ([diagram sources](diagrams/README.md)) |
| **A macOS CI job can queue for a long time** | Cancel and re-run it ([CI/CD](ci-cd.md#when-ci-misbehaves)) |

## Why these are acceptable for 0.1.0

The project's first goal was a **complete, tested vertical slice**: storage, an MCP server, an
agent that uses it, a pleasant terminal, and the engineering around it (types, tests, CI, security
scanning, releases). Breadth, such as more tools or a real CLI, comes after the foundations are
solid. The limitations above are mostly things deliberately left for the next step, and each is
documented here so no one is surprised by it.

## Roadmap

Ideas, grouped by theme and roughly ordered by value. Numbers are not priorities; the project owner
decides ([GOVERNANCE.md](../GOVERNANCE.md)).

### Make it installable

- A real console command with subcommands, for example `taskpilot-mcp serve`, `taskpilot-mcp chat`
  and `taskpilot-mcp tasks`, replacing the placeholder.
- Make the Docker image start the server by default (and let it bind to all interfaces when told
  to).
- Register the PyPI trusted publisher, enable `PUBLISH_TO_PYPI` and publish releases.

### Make it configurable

- Environment variables for the server host and port, and for the URL clients use, so there is one
  setting instead of three constants.
- Settings for the model parameters and the system prompt.
- Read `.env` in the server too.

### Make it more capable

- `delete_task`, `update_task` (title, description, priority), due dates, tags.
- Filtering and sorting in `list_tasks`, and pagination.
- Resources and prompts alongside the tools (MCP supports both).
- Persist chat memory, for example with a SQLite-backed checkpointer, so a conversation can resume.
- Stream the answer text as it is generated.

### Make it safer

- Optional authentication (a bearer token) and TLS for non-local use.
- Host and Origin validation on the HTTP endpoint.
- A schema-migration mechanism before the first schema change.
- Validation of titles and priorities.

### Make it easier to maintain

- Tests that run the server in a container.
- Update `.github/labeler.yml` to the current module names.
- A documentation site built from `docs/` with live Mermaid, if the hosting supports it.

## How a roadmap item becomes real

1. Open an issue (the feature template) describing the problem and the proposed approach.
2. For a change to the tool surface, a new runtime dependency or anything breaking, expect a short
   discussion first ([GOVERNANCE.md](../GOVERNANCE.md#decision-making)).
3. Build it on a branch with tests and docs, following [Development](development.md).
4. Remove the item from this page in the same pull request.
