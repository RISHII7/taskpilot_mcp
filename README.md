# TaskPilot MCP

[![CI](https://github.com/RISHII7/taskpilot_mcp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RISHII7/taskpilot_mcp/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.12 | 3.13](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue.svg)](pyproject.toml)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg)](https://docs.astral.sh/ruff/)
[![Typed: mypy strict](https://img.shields.io/badge/types-mypy%20strict-2a6db2.svg)](pyproject.toml)

**An AI-driven task manager built on the [Model Context Protocol](https://modelcontextprotocol.io).**
TaskPilot publishes a small, persistent task database as MCP tools, and ships a LangChain agent
with a polished terminal chat that lets a free NVIDIA-hosted language model manage your tasks in
plain language.

> *"mark 'Record MCP Tutorial' as in progress"* → the model lists your tasks, finds the right id,
> updates it, lists again to verify, and tells you what it did.

## Contents

- [What is in the box](#what-is-in-the-box)
- [See it work](#see-it-work)
- [Quick start](#quick-start)
- [How it fits together](#how-it-fits-together)
- [Documentation](#documentation)
- [Project layout](#project-layout)
- [Technology](#technology)
- [Quality bar](#quality-bar)
- [Status and limitations](#status-and-limitations)
- [Contributing, security and licence](#contributing-security-and-licence)

## What is in the box

| Piece | What it is | Module |
| --- | --- | --- |
| **MCP server** | A FastMCP server with three tools (`create_task`, `list_tasks`, `update_task_status`) over streamable HTTP | [`server.py`](src/taskpilot_mcp/server.py) |
| **Task storage** | SQLite through the standard library, one `tasks` table, configurable location | [`database.py`](src/taskpilot_mcp/database.py) |
| **Demo client** | A plain FastMCP client that walks through every tool | [`client.py`](src/taskpilot_mcp/client.py) |
| **Agent chat** | A LangChain agent (with conversation memory) that lets a free NVIDIA model call the tools | [`langchain_client.py`](src/taskpilot_mcp/langchain_client.py) |
| **Terminal UI** | Banner, live tool-call lines, task tables, Markdown answers, slash commands, history | [`ui.py`](src/taskpilot_mcp/ui.py) |
| **Engineering** | Strict typing, 402 tests at 100% coverage, a multi-OS CI matrix, security scanning, a tag-driven release pipeline | [docs](docs/ci-cd.md) |

## See it work

This is the real output of the chat's renderers (the model's text is an example):

```text
┌─ TaskPilot ──────────────────────────────────────────────────────────────────┐
│ model  nvidia/nemotron-3-ultra-550b-a55b                                     │
│ tools  create_task, list_tasks, update_task_status                           │
│                                                                              │
│ Ask about your tasks in plain language. Type /help for commands, q to quit.  │
└──────────────────────────────────────────────────────────────────────────────┘
You > mark 'Record MCP Tutorial' as in progress
  -> list_tasks()
  -> update_task_status(task_id='903f8f6b-4ed5-4ffa-903c-75ab880d3d42',
status='in_progress')
  -> list_tasks()
Tasks
┌──────────┬─────────────────────────┬──────────┬─────────────┐
│ ID       │ Title                   │ Priority │ Status      │
├──────────┼─────────────────────────┼──────────┼─────────────┤
│ 903f8f6b │ Record MCP Tutorial     │ high     │ in_progress │
│ 26f5a22e │ Prepare MCP Demo Slides │ medium   │ todo        │
└──────────┴─────────────────────────┴──────────┴─────────────┘
┌─ TaskPilot ──────────────────────────────────────────────────────────────────┐
│ Record MCP Tutorial is now in progress. The other task, Prepare MCP Demo     │
│ Slides, is still todo.                                                       │
└──────────────────────────────────────────────────────────────────────────────┘
You > q
Goodbye!
```

On a real terminal the statuses are coloured (`todo` yellow, `in_progress` cyan, `done` green), a
spinner shows while the model works, and the input line has history, suggestions and tab
completion. See [the terminal UI guide](docs/terminal-ui.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/) (it installs Python 3.12+ for you) and, for the chat, a
free NVIDIA API key from <https://build.nvidia.com>.

```bash
git clone https://github.com/RISHII7/taskpilot_mcp.git
cd taskpilot_mcp
uv sync                                   # create .venv and install the locked dependencies

cp .env.example .env                      # then put NVIDIA_API_KEY=nvapi-... in .env
```

Run the server in one terminal. It creates the database on first start:

```bash
uv run taskpilot-mcp serve
# serves http://127.0.0.1:8000/mcp (--port or TASKPILOT_PORT changes the port)
```

Then, in a second terminal, pick one:

```bash
uv run taskpilot-mcp chat      # the AI chat: needs NVIDIA_API_KEY
uv run taskpilot-mcp tasks     # print the task table: no key, no model
uv run python src/taskpilot_mcp/client.py   # the scripted demo client: no key needed
```

`taskpilot-mcp --help` lists the commands. The scripts in `src/taskpilot_mcp/` still run directly,
and `python -m taskpilot_mcp serve` is the same command.

Try these in the chat: `add a high priority task to record the MCP tutorial`, `what is on my
list?`, `mark the tutorial task as done`, or the commands `/tasks`, `/clear`, `/help`, `q`.

The full walk-through, including Docker and connecting other MCP clients such as Claude Code, is
in [Getting started](docs/getting-started.md).

## How it fits together

![Flowchart: How it fits together](docs/images/readme-how-it-fits-together.png)

The model never touches the database. It only asks, and the MCP server decides what the three
tools do. That is the point of MCP: the same tools serve the chat, the demo client and any other
MCP-aware application. The [architecture guide](docs/architecture.md) has the sequence diagrams
and the reasoning behind each choice.

## Documentation

| Guide | What you will find |
| --- | --- |
| [Getting started](docs/getting-started.md) | Install, configure, run the server, the demo client and the chat, step by step |
| [Configuration](docs/configuration.md) | Every environment variable, file and default |
| [Architecture](docs/architecture.md) | Components, sequence diagrams, data flow and design decisions |
| [MCP server and tools](docs/mcp-server.md) | The tool reference with schemas and examples, plus connecting your own client |
| [Database](docs/database.md) | Schema, where the file lives, inspecting, backing up and resetting |
| [Agent chat](docs/agent-chat.md) | How the agent works, models, memory, commands and rate limits |
| [Terminal UI](docs/terminal-ui.md) | The `ui` module: rendering rules, input handling and fallbacks |
| [Docker](docs/docker.md) | The container image and how to run the server in it |
| [Development](docs/development.md) | Setup, workflow, conventions and how to add a tool |
| [Testing](docs/testing.md) | Test strategy, fixtures, the scripted model and coverage |
| [CI/CD](docs/ci-cd.md) | Every workflow, the required checks and the branch rules |
| [Releasing](docs/releasing.md) | Versioning, the changelog and the tag-driven release |
| [Security](docs/security.md) | Trust boundaries, secrets and the supply chain |
| [Troubleshooting](docs/troubleshooting.md) | Symptom, cause and fix for the problems you are most likely to meet |
| [Limitations and roadmap](docs/limitations-and-roadmap.md) | What does not exist yet, stated plainly |
| [Glossary](docs/glossary.md) | MCP, FastMCP, streamable HTTP and the other terms used here |

The index with suggested reading paths is [docs/README.md](docs/README.md). Project policies live
in the repository root: [CONTRIBUTING](CONTRIBUTING.md), [SECURITY](SECURITY.md),
[CODE_OF_CONDUCT](CODE_OF_CONDUCT.md), [GOVERNANCE](GOVERNANCE.md), [SUPPORT](SUPPORT.md) and the
[CHANGELOG](CHANGELOG.md).

## Project layout

```text
taskpilot_mcp/
├── src/taskpilot_mcp/
│   ├── cli.py                 the `taskpilot-mcp` command: serve, chat, tasks
│   ├── __main__.py            `python -m taskpilot_mcp`
│   ├── __init__.py            package docstring
│   ├── server.py              FastMCP server and the three tools
│   ├── database.py            SQLite storage and data-directory resolution
│   ├── config.py              server address and client URL from the environment
│   ├── client.py              demo client
│   ├── langchain_client.py    LangChain agent and the chat loop
│   ├── ui.py                  terminal rendering and input
│   └── py.typed               PEP 561 marker: the package ships its type hints
├── tests/                     402 tests (pytest, asyncio, 100% coverage)
├── docs/                      the documentation set
├── .github/                   workflows, issue and PR templates, release tooling
├── .mcp.json                  project MCP config for Claude Code and other clients
├── .env.example               template for the git-ignored .env
├── Dockerfile                 multi-stage, non-root image
├── pyproject.toml             packaging and all tool configuration
└── uv.lock                    the locked dependency set
```

## Technology

| Area | Choice |
| --- | --- |
| Language | Python 3.12 and 3.13 |
| MCP | [FastMCP](https://gofastmcp.com) 4.x (server and client) |
| Agent | [LangChain](https://python.langchain.com) 1.x (`create_agent`, `MCPAdapter`) and LangGraph's in-memory checkpointer |
| Model | NVIDIA-hosted models through `langchain-nvidia-ai-endpoints` (default `nvidia/nemotron-3-ultra-550b-a55b`) |
| Storage | SQLite via the standard-library `sqlite3` |
| Terminal | [rich](https://rich.readthedocs.io) and [prompt_toolkit](https://python-prompt-toolkit.readthedocs.io) |
| Tooling | uv, ruff, mypy (strict), pytest, pre-commit |
| Delivery | GitHub Actions, CodeQL, Docker (GHCR), tag-driven releases with an SBOM and provenance |

## Quality bar

- **Types:** `mypy --strict` over source and tests.
- **Tests:** 402 tests, 100% line and branch coverage (the enforced floor is 80%), warnings are
  errors. The real agent loop and the real tools run in tests with a scripted stand-in for the
  model, so the suite needs no key and no network.
- **Matrix:** Python 3.12 and 3.13 on Linux and Windows (required), plus an advisory macOS run on
  3.13.
- **Supply chain:** pinned GitHub Actions, dependency review, a daily `pip-audit`, CodeQL,
  OpenSSF Scorecard, signed provenance and an SBOM on every release.

## Status and limitations

TaskPilot MCP is at **v0.2.0 (alpha)**. The server, storage, demo client and agent chat work and
are tested. Some things are deliberately not built yet; the honest list is in
[Limitations and roadmap](docs/limitations-and-roadmap.md). The ones to know before you start:

- The server has no authentication and listens on `127.0.0.1:8000` by default (`TASKPILOT_HOST` and
  `TASKPILOT_PORT` change that). It is a local tool, not a network service.
- The package is not on PyPI yet; install from a clone.

## Contributing, security and licence

- Contributions are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md) and the
  [development guide](docs/development.md) first.
- Report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md).
- Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
- Licensed under the [Apache License 2.0](LICENSE) (see [NOTICE](NOTICE)). To cite the project, use
  [CITATION.cff](CITATION.cff).
