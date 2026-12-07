# Testing

How the test suite is built, what it covers, and how to write tests that fit in.

## Contents

- [At a glance](#at-a-glance)
- [Running the tests](#running-the-tests)
- [Strategy](#strategy)
- [The test files](#the-test-files)
- [Fixtures](#fixtures)
- [The scripted model](#the-scripted-model)
- [Testing the terminal UI](#testing-the-terminal-ui)
- [Writing a new test](#writing-a-new-test)
- [Mutation checks](#mutation-checks)
- [Coverage](#coverage)
- [What the tests do not cover](#what-the-tests-do-not-cover)

## At a glance

| Fact | Value |
| --- | --- |
| Framework | pytest 9 with `pytest-asyncio` (`asyncio_mode = "auto"`) and `pytest-cov` |
| Tests | **402** |
| Coverage | **100%** of lines and branches (enforced floor: 80%) |
| Warnings | Treated as errors (`filterwarnings = ["error"]`) |
| Network | None |
| API key | None needed |
| Speed | A few seconds |
| Matrix in CI | Python 3.12 and 3.13 on Linux and Windows (required); Python 3.13 on macOS (advisory, never blocks a merge) |

## Running the tests

```bash
uv sync --all-groups

uv run pytest                          # everything
uv run pytest tests/test_server.py     # one file
uv run pytest -k unknown_id            # tests whose name matches
uv run pytest -x -q                    # stop at the first failure, quiet
uv run pytest --cov --cov-report=term-missing   # with a coverage report
```

Your real `data/tasks.db` is never read or written: every test that touches storage uses a
temporary database.

## Strategy

![Flowchart: Strategy](images/testing-strategy.png)

The principle: **replace only what cannot run in CI (the model, a real terminal, the network, your
data), and run everything else for real.** So when the agent test says a task moved to
`in_progress`, the real agent really called the real tool, which really wrote a real SQLite row.

## The test files

| File | Tests | What it covers |
| --- | --- | --- |
| [`test_database.py`](../tests/test_database.py) | 46 | Schema, round trips, duplicate ids, SQL-as-text, Unicode, closed connections, unknown ids, and every rule of data-directory resolution |
| [`test_config.py`](../tests/test_config.py) | 47 | The address settings: defaults, every override, blank and invalid values, IPv6, wildcard hosts, and that the server, demo client and chat really use them |
| [`test_cli.py`](../tests/test_cli.py) | 30 | The `taskpilot-mcp` command: help, version, `serve` options and failures (bad port, taken port, Ctrl+C), `tasks` against the in-memory server, `chat` with the model and the loop replaced, exit codes and messages |
| [`test_server.py`](../tests/test_server.py) | 49 | The three tools through FastMCP's in-memory transport: schemas, defaults, validation, error results, lifecycle, start-up (the lifespan) |
| [`test_client.py`](../tests/test_client.py) | 29 | The demo client against the real server in memory: every helper, error handling, the `__main__` path, the configured URL |
| [`test_langchain_client.py`](../tests/test_langchain_client.py) | 70 | `build_model` (key handling, options, no network), `main`, `main2` (every command, memory, errors, Ctrl+D, empty lines), `run_turn`, output safety, the `__main__` path |
| [`test_ui.py`](../tests/test_ui.py) | 108 | Every renderer, task-table colours and edge cases, tool-result parsing, line helpers, the input fallback, the prompt_toolkit session set-up |
| [`test_release_tools.py`](../tests/test_release_tools.py) | 20 | The release helper script: tag format, version agreement, changelog sections |
| [`test_smoke.py`](../tests/test_smoke.py) | 3 | The package imports, the entry point is callable and the metadata is right |

## Fixtures

Defined in [`tests/conftest.py`](../tests/conftest.py) and in the test modules.

| Fixture | Scope | Purpose |
| --- | --- | --- |
| `db` | per test | Points `database.data_dir` and `database.db_path` at an empty temporary path. Nothing exists yet: no directory, no table |
| `task_db` | per test | Like `db`, but `init_db()` has run, so the table exists and is empty |
| `plain_console` (autouse) | per test | Replaces the shared `ui.console` with a plain, 80-column console (no colour, not a terminal). Makes output identical on a laptop, in CI with `FORCE_COLOR`, and in a narrow terminal |
| `mcp_client` (`test_server.py`) | per test | A connected in-memory FastMCP client for the server, on `task_db` |
| `connected` (`test_client.py`) | per test | Points the demo client module at the real server in memory |
| `in_memory_tools` (`test_langchain_client.py`) | per test | Gives the agent the real MCP tools in process, on an empty temporary database |
| `clean_env` (`test_langchain_client.py`) | per test | Removes the NVIDIA variables so nothing leaks in from your shell or `.env` |
| `fake_terminal` (`test_ui.py`) | per test | Pretends to be an interactive terminal and swaps in a recording `PromptSession` |

## The scripted model

The language model is replaced by `ScriptedChatModel` in `test_langchain_client.py`. It replays a
fixed script of replies and records every message list it was shown.

```python
model = _use_model(
    monkeypatch,
    _call("list_tasks", {}, "c1"),  # 1st reply: a tool call
    _call("update_task_status", {"task_id": "t1", "status": "done"}, "c2"),
    AIMessage(content="Marked it as done."),  # last reply: the answer
)
```

- A reply that is an `AIMessage` with `tool_calls` makes the real agent call that real tool.
- A reply that is an `Exception` is **raised**, which is how the tests simulate a 429 or a dropped
  connection.
- `model.seen` lets a test assert what the model was shown (the system prompt, the earlier turns,
  the tool results), which is how conversation memory and `/clear` are verified.
- The model fails the test if it is called more often than scripted, so an unexpected extra call
  is caught.

Typed input is simulated by patching `builtins.input`; the helper `_type_answers(...)` feeds a list
of lines and records the prompts.

## Testing the terminal UI

- Output functions take an optional `out` console. The tests pass a console that writes into a
  `StringIO`, with a fixed width, and assert on the text.
- Colour is tested by rendering with `force_terminal=True, color_system="standard"` and looking for
  the ANSI code of the status colour in the output.
- `prompt_toolkit` needs a real terminal, so `PromptSession` is replaced by a recording class and
  the tests check how it was constructed and what it was asked. The non-interactive fallback is
  tested with a patched `input`.
- A test proves that the fallback reads in a **worker thread** and does not block the event loop,
  by counting event-loop ticks that happen *while* the input call waits.

## Writing a new test

1. **Pick the file** that matches the module under test.
2. **Use a fixture for storage.** `db` or `task_db` for the database; `mcp_client` for tools. Never
   touch `data/tasks.db`.
3. **Name the behaviour**, not the function: `test_update_task_status_reports_an_unknown_id`.
4. **Arrange, act, assert**, with blank lines between the three.
5. **Assert on outcomes a user could see**: the returned value, the row in the database, the text
   on the screen.
6. **Test the failure path too**: wrong types, missing arguments, unknown ids.
7. **Keep it hermetic**: no network, no sleeping, no dependence on the current directory or on the
   machine's colour settings.
8. **Parametrize** repeated cases with `@pytest.mark.parametrize`.

A minimal server test:

```python
async def test_create_task_always_starts_as_todo(mcp_client: Client[Any]) -> None:
    task = await _create(mcp_client, title="Anything")

    assert task["status"] == "todo"
```

Warnings are errors, so a new deprecation warning from a dependency fails the suite. Fix the cause,
or, if it cannot be avoided, scope a filter narrowly and explain why.

## Mutation checks

Coverage says a line ran, not that a test would notice if it were wrong. For important behaviour,
**break the code on purpose and confirm that a test fails**:

1. Copy the source file somewhere safe (not `git checkout`, which would also discard uncommitted
   work).
2. Make one deliberate mistake: delete a guard, flip a comparison, remove a call.
3. Run the relevant tests. At least one must fail.
4. Restore the file from the copy.

For example: remove the line that returns `[]` for an empty list of tool-result blocks and the
test `test_an_empty_task_list_is_an_empty_list_not_none` fails; change `is not None` to a truthiness
check in `run_turn` and `test_run_turn_replaces_an_earlier_listing_with_an_empty_one` fails. A
mutation that survives means a test is missing or too weak. The terminal UI was checked this way
with 18 deliberate breakages, and every one was caught.

## Coverage

```bash
uv run pytest --cov --cov-report=term-missing
```

Configured in `pyproject.toml`: branch coverage is on, the report lists missing lines, and the run
fails below **80%**. The suite sits at 100%. Lines excluded from the measurement: `if TYPE_CHECKING:`
blocks, `raise NotImplementedError`, bare `...` bodies and `if __name__ == "__main__":` blocks (the
`__main__` paths are exercised separately through `runpy`).

On CI, the Ubuntu/Python 3.13 job writes a Markdown coverage summary to the run page and uploads
`coverage.xml` as an artifact.

## What the tests do not cover

- **The real model.** Whether NVIDIA's model picks the right tool is checked by hand and recorded
  in the PR, because it is non-deterministic, rate limited and needs a key.
- **A real terminal.** The interactive `prompt_toolkit` experience (history keys, ghost text, tab
  completion) is checked by hand; the tests verify how it is configured.
- **The container beyond a smoke test.** CI starts the server in the image and reads the tasks
  back; the chat inside a container and data surviving a container restart are not tested.
- **Live GitHub behaviour.** Workflows are validated by running them; `release_tools.py` has unit
  tests.
