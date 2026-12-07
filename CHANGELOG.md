# Changelog

All notable changes to **TaskPilot MCP** are documented in this file.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

> **Contributing an entry?** Add it under **Unreleased**, in the same PR as the change. See
> [CONTRIBUTING.md](CONTRIBUTING.md#changelog) for the style guide.

## [Unreleased]

## [0.2.1] - 2026-12-07

> **Faster merges.** macOS testing no longer blocks them.

### Changed

- **macOS testing is advisory.** The macOS test is now its own job, `Test (py3.13, macos-latest,
  advisory)`, on Python 3.13 only, and it is not part of `CI success`, so it never blocks a merge.
  The macOS runner pool is often backed up and every pull request was waiting on it. It still runs
  on every pull request and push. The required test matrix is Python 3.12 and 3.13 on Linux and
  Windows. ([#56], [#57])

## [0.2.0] - 2026-12-07

> **A usable command line.** `taskpilot-mcp serve`, `chat` and `tasks` replace the placeholder
> console script, the server address is configurable, and the Docker image runs the server by
> default.

### Added

- **The `taskpilot-mcp` command**: `serve` (with `--host` and `--port`), `chat` and `tasks`,
  plus `--version` and `python -m taskpilot_mcp`, replace the placeholder console script. `tasks`
  prints the task table through the server, with no model and no API key. Errors end as one
  `taskpilot-mcp: error:` line with an exit code (`1` could not do the work, `2` bad option or
  setting). The CI package check now starts the real server from the installed wheel and reads it
  back with `tasks`. ([#45], [#49])
- **Configurable server address**: `TASKPILOT_HOST` and `TASKPILOT_PORT` set where the server
  listens, and `TASKPILOT_URL` (or the same two variables) sets where the demo client and the
  agent chat connect, through the new `taskpilot_mcp.config` module. Defaults are unchanged
  (`http://127.0.0.1:8000/mcp`); `FASTMCP_HOST` still works as a fallback for the host. An invalid
  port or URL stops the program with a message that names the variable. ([#47], [#48])

### Changed

- **The Docker image runs the server by default**: `CMD ["serve", "--host", "0.0.0.0"]` behind the
  `taskpilot-mcp` entrypoint, with `EXPOSE 8000`, so `docker run -p 127.0.0.1:8000:8000
  taskpilot-mcp` serves the tools. Other commands go after the image name
  (`docker run --rm taskpilot-mcp --version`). The CI Docker job now starts the server in the
  image, reads the tasks back from inside the container and checks that the published port
  answers. ([#46], [#50])

### Fixed

- **Labeler path patterns** for `area: server`, `area: tools`, `area: agent` and `area: config` now
  match the real modules (`server.py`, `database.py`, `client.py`, `langchain_client.py`, `ui.py`);
  they matched files that do not exist, so those labels were never applied. ([#43], [#44])

## [0.1.1] - 2026-12-07

> **Documentation and CI fixes.** The complete documentation set, and two CI fixes: Dependabot no
> longer proposes unsupported Python base images and the Labeler runs again. No code changes.

### Added

- **Complete documentation**: a rewritten `README.md` and a `docs/` set covering getting started,
  configuration, architecture, the MCP server, the database, the agent chat, the terminal UI,
  Docker, development, testing, CI/CD, releasing, security, troubleshooting, limitations and a
  glossary. ([#34], [#35])
- **Diagrams as images**: 29 diagrams kept as Mermaid sources in `docs/diagrams/` and rendered to
  PNG in `docs/images/`, so they display in any Markdown viewer. ([#34], [#35])

### Changed

- **Labeler workflow uses `pull_request`** instead of `pull_request_target`, which GitHub has
  blocked on public repositories without an Actions policy since 2026-12-02 (every run ended in
  `startup_failure`). Forked and Dependabot PRs are skipped. ([#39], [#40])
- **Dependabot ignores Python minor and major bumps of the Docker base image**, so the image
  only moves together with the CI matrix and the package classifiers. Dependabot's 3.12 to 3.15
  bump failed because the locked `orjson` has no Python 3.15 wheel. ([#36], [#37])

## [0.1.0] - 2026-12-07

> **First release.** Repository foundation, task storage, a working MCP server with a demo
> client, and a LangChain agent chat with a terminal UI that drives the tools with a free NVIDIA
> model. The `taskpilot-mcp` console script is still a placeholder.

### Added

- **Project MCP config**: `.mcp.json` registers the local server (`http://127.0.0.1:8000/mcp`)
  for MCP-aware tools such as Claude Code, so a fresh clone can connect without set-up.
  ([#29], [#30])
- **Terminal UI for the agent chat**: `taskpilot_mcp.ui`, built on `rich` and `prompt_toolkit`.
  ([#27], [#28])
  - A welcome banner (model, tools, how to get help), a spinner while the model works, and every
    tool call shown as it happens (`-> update_task_status(task_id='...', status='done')`).
  - Task lists appear as a table with a colour per status; the answer is rendered as Markdown
    in a panel; errors are shown in a panel and the chat carries on, with a hint for rate limits.
  - Slash commands: `/tasks` (straight from the database, no model call), `/clear` (a new
    conversation), `/help`, `/quit`. `q`, `exit` and Ctrl+D still leave the chat.
  - On a real terminal the prompt keeps arrow-key history across sessions (in the data
    directory), suggests earlier lines and completes the slash commands. Pipes and redirects
    fall back to plain input, and boxes degrade to ASCII on a console that cannot draw them.
  - Text from the model, the user or the database is never parsed as markup, so a task titled
    `[red]oops[/red]` prints as typed.
  - 108 new tests for the renderers and input handling, plus chat-flow tests for every command
    and for the failure paths.
- **AI agent client**: `taskpilot_mcp.langchain_client`, a LangChain agent that loads the MCP
  server's tools and lets a free NVIDIA-hosted model call them (default
  `nvidia/nemotron-3-ultra-550b-a55b`). ([#25], [#26])
  - Two flows: `main()` moves one task to `in_progress` and verifies it; `main2()` is an
    interactive chat with conversation memory.
  - Configured with `NVIDIA_API_KEY` (a free key from build.nvidia.com, kept in the git-ignored
    `.env`) and an optional `NVIDIA_MODEL`. A missing key fails immediately with a clear message.
  - Printing the model's answer no longer crashes on a console that cannot encode a symbol such
    as a check mark.
  - Tests run the real agent loop and tools in memory with a scripted model, so they need no key
    and no network.
- **MCP server**: `taskpilot_mcp.server`, a FastMCP server (`MCP SERVER ACL`) served over
  streamable HTTP at `http://127.0.0.1:8000/mcp`, exposing the storage layer as three tools.
  ([#19], [#20])
  - `create_task(title, priority="medium", description="")`: stores a task with a generated
    UUID and the status `todo`, and returns it.
  - `list_tasks()`: returns every stored task.
  - `update_task_status(task_id, status)`: `status` is limited to `todo`, `in_progress` or
    `done`; returns the updated task, or an error dictionary for an unknown id.
  - Creates `data/` and the `tasks` table on start-up, so a fresh checkout works without manual
    set-up; existing tasks are never touched. ([#21], [#22])
- **Demo client**: `taskpilot_mcp.client`, which lists the tools, creates a task, then updates
  *that* task using the id the server returned. An error reply to the update raises
  `RuntimeError` instead of being ignored. ([#19], [#20])
- **Server and client tests**: 45 and 29 tests that drive the real tools through FastMCP's
  in-memory transport on a temporary database; shared fixtures in `tests/conftest.py`. The
  database tests grew from 11 to 30. Total coverage stays at 100%. ([#19], [#20])
- **Task storage**: SQLite persistence layer, `taskpilot_mcp.database`, on the standard-library
  `sqlite3` (no new dependency). Tasks live in `data/tasks.db`. ([#17], [#18])
  - `init_db()`: creates `data/` and the `tasks` table; safe to call repeatedly.
  - `save_task()`: inserts a task; a duplicate `task_id` raises `sqlite3.IntegrityError`.
  - `update_task_status_in_db()`: updates a status and returns the record, or an error
    dictionary for an unknown id.
  - `get_all_tasks()`: returns every task as a dictionary.
  - **Data directory**: set `TASKPILOT_DATA_DIR` to choose where `tasks.db` is stored (`~` and
    relative paths work; blank is ignored). Without it, a source checkout keeps using
    `<project root>/data` and an installed package uses `./data`. ([#23], [#24])
- **Project scaffold**: `src`-layout package `taskpilot-mcp` for Python 3.12+, managed with
  [uv](https://docs.astral.sh/uv/).
  - Committed `uv.lock`, a `taskpilot-mcp` console script and a `.env.example` template.
  - Runtime dependencies: `fastmcp`, `langchain[mcp]`, `langchain-openai`, `dotenv`, `uuid`,
    `asyncio`.
- **Packaging metadata**: SPDX license (`Apache-2.0`), license files, keywords, classifiers,
  project URLs and a PEP 561 `py.typed` marker. ([#1])
- **Developer tooling**: Ruff (lint and format), strict mypy, pytest with `pytest-asyncio` and
  branch coverage (80% floor), `pip-audit`. ([#1])
  - `pre-commit` hooks: hygiene checks, Ruff, gitleaks, mypy, a Conventional Commit message
    check, and a guard against committing directly to `main` or `dev`.
- **Continuous integration**: lint and type-check; tests on Python 3.12 and 3.13 across Linux,
  macOS and Windows; package build and clean-install check; Docker build and smoke test; one
  aggregate `CI success` status check. ([#2])
- **Container image**: multi-stage, non-root (uid 10001) `Dockerfile` built from the locked
  dependencies, with OCI labels. ([#2])
- **Security automation**: CodeQL (Python and GitHub Actions), dependency review, daily
  `pip-audit`, `zizmor` workflow audit, OpenSSF Scorecard. ([#3])
- **Repository automation**: Conventional Commit PR-title check, required changelog entry,
  path-based PR labels, labels managed as code, stale-issue handling, and grouped weekly
  Dependabot updates for GitHub Actions, uv and Docker. ([#3])
- **Release pipeline**: tag-driven workflow. ([#4])
  - Verifies the tag, `pyproject.toml` version, changelog section and branch.
  - Builds distributions with a CycloneDX SBOM and signed provenance attestations.
  - Creates the GitHub Release, publishes a multi-architecture image to GHCR, and publishes to
    PyPI through trusted publishing (opt-in).
- **Community health files**: [Code of Conduct](CODE_OF_CONDUCT.md) (Contributor Covenant 2.1),
  [contributing guide](CONTRIBUTING.md), [security policy](SECURITY.md),
  [support guide](SUPPORT.md), [governance](GOVERNANCE.md), `CODEOWNERS`, issue forms (bug,
  feature, documentation), a pull-request template and `CITATION.cff`. ([#5])
- **License**: [Apache License 2.0](LICENSE) with a [NOTICE](NOTICE) file.

### Changed

- The Docker image now stores tasks in a `/data` volume (owned by the non-root user, with
  `TASKPILOT_DATA_DIR=/data`), so they survive container restarts. ([#23], [#24])
- New runtime dependencies for the chat UI: `rich` (now declared directly; it was already
  installed through LangChain) and `prompt-toolkit`. ([#27], [#28])
- The interactive chat no longer sends a placeholder first message to the model; it waits for
  your question and shows the banner first. ([#27], [#28])
- New runtime dependency: `langchain-nvidia-ai-endpoints`. The agent uses NVIDIA instead of
  OpenAI; `langchain-openai` stays installed. ([#25], [#26])
- `taskpilot_mcp.database`: functions reordered (`get_all_tasks()` before
  `update_task_status_in_db()`), the manual smoke run now checks an existing and an unknown
  id, and every function is documented. Behaviour is unchanged. ([#19], [#20])
- `.gitignore` now excludes the local `data/` directory and SQLite files (`*.db`, `*.sqlite`,
  `*.sqlite3`), so the runtime task database is never committed. ([#17], [#18])

### Fixed

- The database no longer lands in the Python installation or the image's virtualenv when the
  project is installed as a package or run in Docker. ([#23], [#24])

### Security

- Secret scanning with push protection, Dependabot alerts and security updates, and private
  vulnerability reporting are enabled for the repository.
- All third-party GitHub Actions are pinned to full commit SHAs, and every workflow declares
  least-privilege `permissions`. ([#3])

[Unreleased]: https://github.com/RISHII7/taskpilot_mcp/compare/v0.2.1...dev
[0.2.1]: https://github.com/RISHII7/taskpilot_mcp/releases/tag/v0.2.1
[0.2.0]: https://github.com/RISHII7/taskpilot_mcp/releases/tag/v0.2.0
[0.1.1]: https://github.com/RISHII7/taskpilot_mcp/releases/tag/v0.1.1
[0.1.0]: https://github.com/RISHII7/taskpilot_mcp/releases/tag/v0.1.0
[#46]: https://github.com/RISHII7/taskpilot_mcp/issues/46
[#57]: https://github.com/RISHII7/taskpilot_mcp/pull/57
[#56]: https://github.com/RISHII7/taskpilot_mcp/issues/56
[#50]: https://github.com/RISHII7/taskpilot_mcp/pull/50
[#45]: https://github.com/RISHII7/taskpilot_mcp/issues/45
[#49]: https://github.com/RISHII7/taskpilot_mcp/pull/49
[#47]: https://github.com/RISHII7/taskpilot_mcp/issues/47
[#48]: https://github.com/RISHII7/taskpilot_mcp/pull/48
[#43]: https://github.com/RISHII7/taskpilot_mcp/issues/43
[#44]: https://github.com/RISHII7/taskpilot_mcp/pull/44
[#39]: https://github.com/RISHII7/taskpilot_mcp/issues/39
[#40]: https://github.com/RISHII7/taskpilot_mcp/pull/40
[#36]: https://github.com/RISHII7/taskpilot_mcp/issues/36
[#37]: https://github.com/RISHII7/taskpilot_mcp/pull/37
[#34]: https://github.com/RISHII7/taskpilot_mcp/issues/34
[#35]: https://github.com/RISHII7/taskpilot_mcp/pull/35
[#32]: https://github.com/RISHII7/taskpilot_mcp/issues/32
[#33]: https://github.com/RISHII7/taskpilot_mcp/pull/33
[#1]: https://github.com/RISHII7/taskpilot_mcp/pull/1
[#2]: https://github.com/RISHII7/taskpilot_mcp/pull/2
[#3]: https://github.com/RISHII7/taskpilot_mcp/pull/3
[#4]: https://github.com/RISHII7/taskpilot_mcp/pull/4
[#5]: https://github.com/RISHII7/taskpilot_mcp/pull/5
[#17]: https://github.com/RISHII7/taskpilot_mcp/issues/17
[#18]: https://github.com/RISHII7/taskpilot_mcp/pull/18
[#19]: https://github.com/RISHII7/taskpilot_mcp/issues/19
[#20]: https://github.com/RISHII7/taskpilot_mcp/pull/20
[#21]: https://github.com/RISHII7/taskpilot_mcp/issues/21
[#22]: https://github.com/RISHII7/taskpilot_mcp/pull/22
[#23]: https://github.com/RISHII7/taskpilot_mcp/issues/23
[#24]: https://github.com/RISHII7/taskpilot_mcp/pull/24
[#25]: https://github.com/RISHII7/taskpilot_mcp/issues/25
[#26]: https://github.com/RISHII7/taskpilot_mcp/pull/26
[#27]: https://github.com/RISHII7/taskpilot_mcp/issues/27
[#28]: https://github.com/RISHII7/taskpilot_mcp/pull/28
[#29]: https://github.com/RISHII7/taskpilot_mcp/issues/29
[#30]: https://github.com/RISHII7/taskpilot_mcp/pull/30
