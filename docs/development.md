# Development guide

Everything you need to change the code: set-up, the daily loop, conventions, and a step-by-step
recipe for adding a tool. The project rules (branching, commit style, merge policy) are in
[CONTRIBUTING.md](../CONTRIBUTING.md); this guide is the practical companion.

## Contents

- [Set-up](#set-up)
- [Project layout](#project-layout)
- [The daily loop](#the-daily-loop)
- [Quality gates, locally](#quality-gates-locally)
- [Code conventions](#code-conventions)
- [Adding a tool](#adding-a-tool)
- [Changing the agent or the UI](#changing-the-agent-or-the-ui)
- [Dependencies](#dependencies)
- [Working with the real model](#working-with-the-real-model)
- [Common pitfalls](#common-pitfalls)

## Set-up

```bash
git clone https://github.com/RISHII7/taskpilot_mcp.git
cd taskpilot_mcp
git switch dev                         # branch from dev, not main

cp .env.example .env                   # your own values; .env is git-ignored
uv sync --all-groups                   # runtime and dev dependencies into .venv
uv run pre-commit install --install-hooks
```

`uv run` always uses the project's `.venv`, so you rarely need to activate it. The hooks install for
both `pre-commit` and `commit-msg`.

## Project layout

```text
src/taskpilot_mcp/    the package (src layout, typed: py.typed)
tests/                pytest suite; shared fixtures in conftest.py
docs/                 this documentation
.github/workflows/    CI, security, release and repository automation
.github/scripts/      release_tools.py, used by the release workflow (and tested)
```

Module responsibilities are in [Architecture](architecture.md#components).

## The daily loop

![Flowchart: The daily loop](images/development-the-daily-loop.png)

1. **Open an issue** describing the change (for anything beyond a tiny fix).
2. **Branch from `dev`**, named `<type>/<short-kebab-description>` such as `feat/delete-task`.
3. **Commit in small, atomic steps** using [Conventional Commits](https://www.conventionalcommits.org/):
   `feat: add a delete_task tool`. Each commit should build and pass the tests.
4. **Add tests and update the docs** in the same branch.
5. **Add a changelog entry** under `[Unreleased]` in `CHANGELOG.md`, in the existing style.
6. **Open a PR into `dev`** with a Conventional Commit title, and link the issue.
7. **Wait for the required checks**, then merge with a **merge commit** (squash and rebase are
   disabled). Branches are kept.

## Quality gates, locally

Run these before you push; CI runs the same:

| Command | What it checks |
| --- | --- |
| `uv run ruff check .` | Lint (pycodestyle, pyflakes, isort, bugbear, pyupgrade, bandit, simplify, pytest style, async, no stray `print`, pylint) |
| `uv run ruff format .` | Formatting (line length 100, double quotes). Use `--check` to only verify |
| `uv run mypy` | Strict type checking of `src` and `tests` |
| `uv run pytest` | The tests; warnings are errors |
| `uv run pytest --cov` | The same with coverage; the build fails under **80%** (the suite is at 100%) |
| `uv run pre-commit run --all-files` | Everything the commit hooks run, including secret scanning with gitleaks |
| `uv build` | Builds the sdist and wheel |
| `docker build -t taskpilot-mcp .` | Builds the image |

The commit hooks run Ruff, mypy, gitleaks, file hygiene checks and a Conventional Commit message
check, and refuse a commit made directly on `main` or `dev`.

## Code conventions

**Types.** The whole codebase is checked with `mypy --strict`. Annotate every function, including
return types (`-> None`). Prefer precise types; use `Any` only where the shape is genuinely only
known at run time (for example an MCP tool result) and say why in a comment.

**Docstrings.** Every module, public function and class has a docstring. Functions use the Google
style with `Args:`, `Returns:` and `Raises:` where relevant. Constants that deserve explanation
get a `#:` comment above them.

**Comments explain why, not what.** A comment should tell a reader something the code cannot, such
as the reason for a design choice or a trap that was fallen into once.

**No `print`.** Ruff's `T20` rule forbids it. The demo scripts and the smoke run that need it carry
`# noqa: T201`; the chat prints through `ui`.

**Security rules the linter enforces** (`S`): no `assert` in source, no unsafe subprocess use, and
so on. Tests are allowed `assert`.

**Text from outside is data.** In UI code, never pass model output, user input or database values
as a `rich` markup string. Wrap them in `Text(...)` or render them as Markdown.

**SQL is parameterised.** Never build SQL with string formatting; bind values with `?`.

**Connections are closed.** Open a connection, use it, close it in `finally`.

**Keep layers apart** ([Architecture](architecture.md#layers-and-dependency-rules)): `ui.py` knows
nothing about models or servers; only `server.py` and `database.py` touch tasks.

**Line length** is 100. Ruff formats; do not fight it.

## Adding a tool

This walks through a **hypothetical** `delete_task` tool end to end. It is an illustration, not part
of the code today. Every tool follows the same shape, so the steps apply to any new one.

![Flowchart: Adding a tool](images/development-adding-a-tool.png)

### 1. Storage function in `database.py`

Keep the SQL in the storage layer, parameterised, with a closed connection. Report an unknown id
the same way the other functions do:

```python
def delete_task_from_db(task_id: str) -> dict[str, str]:
    """Delete one task and return it, or ``{"error": "..."}`` if no task has this id."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        record = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if record is not None:
            conn.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))
            conn.commit()
    finally:
        conn.close()
    if record is None:
        return {"error": f"the task_id {task_id} does not exist"}
    return dict(record)
```

### 2. Tool in `server.py`

Import the function and register the tool. The **type hints become the input schema** and the
**docstring becomes the argument descriptions**, which the model reads, so write both carefully:

```python
@mcp.tool(name="delete_task", description="Delete one task by its ID and return the deleted task")
def delete_task(task_id: str) -> dict[str, str]:
    """Delete one task, identified by its ID.

    Args:
        task_id: Id returned by ``create_task`` or ``list_tasks``.

    Returns:
        The deleted task, or ``{"error": "..."}`` if no task has this id.
    """
    return delete_task_from_db(task_id)
```

For a tool with a fixed set of values, use a `Literal[...]` type so the schema carries an enum and
bad values are rejected before your function runs (as `update_task_status` does).

### 3. Tests

Cover the storage function in `tests/test_database.py` (it uses the `db` fixture, so the real
database is never touched) and the tool in `tests/test_server.py` through the in-memory client:

```python
async def test_delete_task_removes_and_returns_the_task(mcp_client: Client[Any]) -> None:
    created = await _create(mcp_client, title="Throw away")

    result = await mcp_client.call_tool("delete_task", {"task_id": created["task_id"]})

    assert result.data == created
    assert database.get_all_tasks() == []


async def test_delete_task_reports_an_unknown_id(mcp_client: Client[Any]) -> None:
    result = await mcp_client.call_tool("delete_task", {"task_id": "ghost"})

    assert "does not exist" in result.data["error"]
```

Two existing tests **will fail until you update them, on purpose**: the one asserting the server
publishes *exactly* the set of tools (`test_server_publishes_exactly_the_three_task_tools`), and any
test that pins the tool list. Update the expected set, and rename the test if its name now lies.

Aim for the cases a user (or a model) can hit: success, unknown id, wrong types, missing
arguments, and that nothing else changed. See [Testing](testing.md).

### 4. Try it

Restart the server (the tool list is read once at start-up), then use the demo client, `/tasks` in
the chat, or ask the chat in plain language: the agent picks up the new tool automatically because
it loads whatever the server publishes.

### 5. Docs and changelog

- Add the tool to the reference in [MCP server and tools](mcp-server.md) (schema, example, errors).
- Update statements that count the tools ("three tools") in the README and the docs.
- Mention behaviour users will notice in the changelog under `[Unreleased]`.
- If the system prompt or chat should know about it, adjust `SYSTEM_PROMPT` and its test.

### 6. Pull request

Follow [the daily loop](#the-daily-loop). Mention the new tool surface in the PR; per
[GOVERNANCE.md](../GOVERNANCE.md) a change to the tool surface is a "significant change" that is
discussed in an issue first.

## Changing the agent or the UI

- **Agent behaviour** lives in `langchain_client.py` (`build_model`, `run_turn`, `handle_command`,
  `main`, `main2`). Tests replace `build_model` with a scripted model and `mcp_adapter` with an
  in-memory server; see [Testing](testing.md#the-scripted-model).
- **Output** lives in `ui.py` ([Terminal UI](terminal-ui.md#customising)). A new command needs the
  entry in `ui.COMMANDS` and a branch in `handle_command`, plus tests for both.
- The chat prints through `ui`; do not call `print` in new code.

## Dependencies

Runtime dependencies are declared in `pyproject.toml`; the exact versions are locked in `uv.lock`,
which is committed.

```bash
uv add some-package           # runtime dependency; updates pyproject.toml and uv.lock
uv add --dev some-tool        # development dependency
uv lock --upgrade-package x   # bump one package
uv sync --all-groups          # install what the lock says
```

CI runs with `UV_LOCKED=1`, so a `pyproject.toml` change without the matching `uv.lock` fails. A
**new runtime dependency is a significant change**: raise it in an issue first, and note it in the
changelog. Dependabot proposes weekly grouped updates to `dev`.

## Working with the real model

Automated tests never call NVIDIA. To check real behaviour, run the server and the chat by hand
([Getting started](getting-started.md)), ideally against a throwaway database so no real tasks are
touched:

```bash
TASKPILOT_DATA_DIR="$(mktemp -d)" uv run python src/taskpilot_mcp/server.py
```

Record what you observed in the PR description. Live behaviour (does the model pick the right
tool, map "in progress" to `in_progress`) is a manual check by design.

## Common pitfalls

| Pitfall | What to do |
| --- | --- |
| A client says `Unknown tool` after you added one | Restart the server |
| A test hits your real database | It must use the `db` or `task_db` fixture; never call `database` functions without one |
| `filterwarnings = error` turns a library warning into a failure | Fix the cause. Do not add a blanket ignore; if a specific third-party warning cannot be avoided, scope the filter narrowly and say why |
| Output differs on CI | CI sets `FORCE_COLOR`; the `plain_console` fixture in `conftest.py` pins the shared console for tests. Use it rather than asserting on colour codes |
| Windows console crashes on a symbol | Printing goes through `make_output_safe()` in the chat; for ad hoc scripts set `PYTHONUTF8=1` |
| `git checkout <file>` to undo an experiment loses uncommitted work | Copy the file aside first (mutation checks use backup copies for exactly this reason) |
| Pre-commit refuses a commit on `dev` or `main` | Work on a branch |
