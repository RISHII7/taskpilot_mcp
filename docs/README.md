# TaskPilot MCP documentation

This is the documentation for **TaskPilot MCP v0.1.0**. It describes what the code does today.
Where something does not exist yet, the text says so; the full list is in
[Limitations and roadmap](limitations-and-roadmap.md).

## Pick a path

![Flowchart: Pick a path](images/docs-index-pick-a-path.png)

| If you want to... | Read, in this order |
| --- | --- |
| Run it and talk to your tasks | [Getting started](getting-started.md), then [Agent chat](agent-chat.md) |
| Connect your own MCP client (Claude Code, an IDE, a script) | [MCP server and tools](mcp-server.md) |
| Understand how it works | [Architecture](architecture.md), then [Database](database.md) and [Terminal UI](terminal-ui.md) |
| Change the code or add a tool | [Development](development.md), [Testing](testing.md) |
| Understand the automation on GitHub | [CI/CD](ci-cd.md), [Releasing](releasing.md) |
| Assess the security of it | [Security](security.md), plus [SECURITY.md](../SECURITY.md) |
| Fix something that broke | [Troubleshooting](troubleshooting.md) |
| Look up a setting | [Configuration](configuration.md) |
| Look up a term | [Glossary](glossary.md) |

## All documents

| Document | Summary |
| --- | --- |
| [getting-started.md](getting-started.md) | Prerequisites, install, configure, run the server, the demo client and the chat, and connect Claude Code |
| [configuration.md](configuration.md) | Environment variables, files, defaults, and the values that are fixed in code |
| [architecture.md](architecture.md) | System context, components, sequence diagrams, error handling and the design decisions |
| [mcp-server.md](mcp-server.md) | The three tools in detail: schemas, examples, errors, transport and clients |
| [database.md](database.md) | The `tasks` table, data-directory resolution, inspection, backup and reset |
| [agent-chat.md](agent-chat.md) | The LangChain agent: model, memory, streaming, commands, rate limits and programmatic use |
| [terminal-ui.md](terminal-ui.md) | The `ui` module: what each function draws, the safety rules and the input line |
| [docker.md](docker.md) | The image, its layout, how to build and run it, and what CI checks |
| [development.md](development.md) | Setup, daily commands, code conventions and a step-by-step guide to adding a tool |
| [testing.md](testing.md) | How the tests are built, the fixtures, the scripted model and how to write new tests |
| [ci-cd.md](ci-cd.md) | Every workflow, the required checks, branch rules and repository automation |
| [releasing.md](releasing.md) | Versioning, changelog, the release PR, the tag and what the workflow publishes |
| [security.md](security.md) | Assets, trust boundaries, secret handling and supply-chain controls |
| [troubleshooting.md](troubleshooting.md) | Symptoms, causes and fixes |
| [limitations-and-roadmap.md](limitations-and-roadmap.md) | Known limitations and what could come next |
| [glossary.md](glossary.md) | Terms used throughout |

## Conventions used in these documents

- Commands assume a clone of the repository as the working directory and [uv](https://docs.astral.sh/uv/)
  as the tool runner, so they start with `uv run`. Inside an activated virtual environment, drop
  `uv run`.
- Commands are shown for a POSIX shell. On Windows PowerShell, use `Copy-Item` instead of `cp` and
  `$env:NAME = "value"` instead of `NAME=value cmd`.
- `127.0.0.1:8000` is the address the server listens on by default; `TASKPILOT_HOST` and
  `TASKPILOT_PORT` change it (see [Configuration](configuration.md#taskpilot_host)).
- Diagrams are images (`docs/images/*.png`) so they look the same in every viewer: GitHub, an editor
  preview or a package page. Their editable [Mermaid](https://mermaid.js.org) sources are in
  [`docs/diagrams/`](diagrams/README.md), together with the command that redraws them.
- "The model" means the NVIDIA-hosted language model the agent chat talks to. "The server" means
  the MCP server. They are different things, and keeping them apart is the key to the design.

## Keeping the docs true

These documents are part of the code review. A change that alters a tool's schema, a default, a
command or a workflow should change the matching document in the same pull request; the
[pull request template](../.github/PULL_REQUEST_TEMPLATE.md) asks for it. Found a mistake? Open a
[documentation issue](https://github.com/RISHII7/taskpilot_mcp/issues/new?template=documentation.yml).
