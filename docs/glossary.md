# Glossary

The terms used across the documentation, in alphabetical order within each group.

## Contents

- [The protocol and the servers](#the-protocol-and-the-servers)
- [The agent and the model](#the-agent-and-the-model)
- [Storage](#storage)
- [The terminal](#the-terminal)
- [Engineering](#engineering)
- [Delivery and security](#delivery-and-security)

## The protocol and the servers

| Term | Meaning |
| --- | --- |
| **Client (MCP client)** | A program that connects to an MCP server and uses its tools. Here: the demo client, the agent chat, Claude Code |
| **FastMCP** | The Python framework TaskPilot uses to write the MCP server and the demo client |
| **Lifespan** | A FastMCP hook that runs once when the server starts (and once when it stops). TaskPilot uses it to create the database table |
| **MCP (Model Context Protocol)** | An open protocol that lets AI applications discover and call tools exposed by a server, in a uniform way. See <https://modelcontextprotocol.io> |
| **MCP server** | A program that publishes tools (and optionally resources and prompts) over MCP. Here: `server.py` |
| **Prompt (MCP)** | A reusable prompt template a server can offer. TaskPilot offers none |
| **Resource (MCP)** | Read-only data a server can expose. TaskPilot offers none |
| **Schema (tool schema)** | The JSON Schema describing a tool's arguments. It is generated from the function's type hints, and it is what the model reads to learn how to call the tool |
| **Session** | One connection between a client and a server, started with an initialisation handshake |
| **Streamable HTTP** | The MCP transport that carries a session over HTTP. TaskPilot serves it at `http://127.0.0.1:8000/mcp` |
| **Tool** | A function a server publishes for clients (and models) to call, with a name, a description and a schema. TaskPilot has `create_task`, `list_tasks` and `update_task_status` |
| **Tool call** | A request, chosen by the model, to run a tool with given arguments |
| **Transport** | How MCP messages travel: here, streamable HTTP |

## The agent and the model

| Term | Meaning |
| --- | --- |
| **Agent** | A language model in a loop with tools: it may call a tool, read the result, call another, and finally answer |
| **Checkpointer** | LangGraph's store for conversation state. TaskPilot uses `InMemorySaver`, so memory lasts only while the process runs |
| **ChatNVIDIA** | LangChain's client for NVIDIA-hosted chat models |
| **LangChain** | The library that provides the agent loop (`create_agent`) and the MCP adapter |
| **LangGraph** | The library under LangChain's agents; provides the checkpointer and the streaming of updates |
| **MCPAdapter** | LangChain's bridge that loads an MCP server's tools as LangChain tools |
| **Model (language model)** | The AI that reads your message and decides what to do. Here: an NVIDIA-hosted model, `nvidia/nemotron-3-ultra-550b-a55b` by default |
| **NVIDIA API catalog** | NVIDIA's hosted-model service at build.nvidia.com. It has a free tier and an OpenAI-compatible endpoint |
| **Prompt injection** | Text that tries to make a model ignore its instructions. A risk whenever a model reads data it did not write, such as task descriptions |
| **Rate limit / 429** | A cap on requests per minute. Exceeding it returns HTTP status 429. The free tier allows about 40 per minute |
| **Stream mode `updates`** | LangGraph's way of reporting each step of the agent as it happens. The chat uses it to show tool calls live |
| **System prompt** | Standing instructions given to the model before the conversation |
| **Thinking** | A model mode in which it reasons before answering. Enabled, but not displayed |
| **Thread id** | The key that identifies one conversation in the checkpointer. `/clear` starts a new one |
| **Tool calling** | A model's ability to answer with a structured request to run a tool instead of plain text |

## Storage

| Term | Meaning |
| --- | --- |
| **Data directory** | The folder that holds `tasks.db` and `chat_history`. Chosen by `TASKPILOT_DATA_DIR`, otherwise `<project root>/data` or `./data` |
| **Idempotent** | Safe to repeat with the same effect. `init_db()` is idempotent: running it twice changes nothing the second time |
| **Parameterised query** | An SQL statement with `?` placeholders; the values are passed separately and can never be read as SQL |
| **SQLite** | A database in a single file, with no server. Accessed through Python's standard `sqlite3` module |
| **Status** | A task's state: `todo`, `in_progress` or `done` |
| **UUID** | A random 128-bit identifier, written like `903f8f6b-4ed5-4ffa-903c-75ab880d3d42`. Used as the task id |

## The terminal

| Term | Meaning |
| --- | --- |
| **ANSI codes** | The escape sequences terminals use for colour |
| **ASCII fallback** | Drawing boxes with `+ - \|` when a console cannot show Unicode box characters |
| **cp1252** | The legacy Windows text encoding that cannot represent symbols such as a check mark. Pipes and some consoles still use it |
| **Markup** | `rich`'s `[bold]...[/bold]` syntax. TaskPilot never lets outside text be parsed as markup |
| **Panel** | A bordered box around content (the banner, the answer, an error) |
| **prompt_toolkit** | The library behind the input line: history, ghost suggestions, completion, a hint bar |
| **rich** | The library that draws tables, panels, Markdown and spinners |
| **Slash command** | A chat line that starts with `/` and is handled by the chat itself, such as `/tasks` |
| **TTY** | A real interactive terminal, as opposed to a pipe or a redirect |

## Engineering

| Term | Meaning |
| --- | --- |
| **asyncio** | Python's framework for asynchronous code. The agent and chat are `async` |
| **Branch coverage** | Coverage that checks both outcomes of every decision, not just that a line ran |
| **Conventional Commits** | A message format: `type(scope): summary`, such as `feat: add a tool`. Enforced locally and on PR titles |
| **Coverage** | The share of code the tests run. TaskPilot's floor is 80%; it is at 100% |
| **gitleaks** | A tool that scans for secrets; runs before each commit |
| **Lockfile (`uv.lock`)** | The exact version of every dependency, so installs are reproducible |
| **mypy (strict)** | The static type checker, in its strictest mode |
| **Mutation check** | Breaking the code on purpose to confirm a test fails ([Testing](testing.md#mutation-checks)) |
| **pre-commit** | A framework that runs checks on each commit |
| **pytest** | The test framework. `asyncio_mode = "auto"` lets tests be `async def` without markers |
| **Ruff** | The linter and formatter |
| **Scripted model** | The test stand-in that replays fixed replies instead of calling a real model |
| **src layout** | Keeping the package under `src/` so tests import the installed package, not the folder |
| **uv** | The Python package and project manager used to run everything |

## Delivery and security

| Term | Meaning |
| --- | --- |
| **Attestation / provenance** | A signed statement of how and where an artifact was built, so it can be verified |
| **CodeQL** | GitHub's static security analysis |
| **Dependabot** | GitHub's bot that proposes dependency updates |
| **GHCR** | GitHub Container Registry, where the Docker image is published |
| **Keep a Changelog** | The format of `CHANGELOG.md`: an `Unreleased` section, then dated releases with Added, Changed, Fixed and so on |
| **Merge commit** | A merge that keeps every commit and records the merge itself. The only merge method allowed here |
| **OCI** | The open container standard; the image carries OCI labels (title, source, licence, version) |
| **OpenSSF Scorecard** | An automated score of a repository's security practices |
| **pip-audit** | A tool that checks installed dependency versions against known vulnerabilities |
| **Ruleset** | A GitHub rule set protecting branches or tags (no direct push, required checks, and so on) |
| **SBOM** | Software bill of materials: the list of components in a release (CycloneDX format here) |
| **Semantic Versioning (SemVer)** | `MAJOR.MINOR.PATCH` version numbers. While `0.x`, minors may break |
| **Trusted publishing** | Publishing to PyPI through a verified GitHub workflow identity, with no stored token |
| **zizmor** | A tool that audits GitHub Actions workflows for insecure patterns |
