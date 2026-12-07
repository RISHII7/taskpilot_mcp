# Terminal UI

The look and the input line of the agent chat: the [`ui`](../src/taskpilot_mcp/ui.py) module,
built on [rich](https://rich.readthedocs.io) for output and
[prompt_toolkit](https://python-prompt-toolkit.readthedocs.io) for input.

## Contents

- [What it draws](#what-it-draws)
- [The input line](#the-input-line)
- [Rules the module follows](#rules-the-module-follows)
- [Function reference](#function-reference)
- [Fallbacks](#fallbacks)
- [Customising](#customising)
- [How it is tested](#how-it-is-tested)

## What it draws

| Element | Function | Look |
| --- | --- | --- |
| Welcome banner | `banner(model, tool_names)` | Cyan panel: the model, the tools, and a hint about `/help` and `q` |
| Spinner | `thinking()` | `Thinking...` with a spinner while the model works; the text changes to `Running <tool>...` during a tool call |
| Tool-call line | `tool_call_line(name, args)` | Dim `  -> name(arg='value')`, printed the moment the model decides on the call |
| Tools table | `tools_table(tools)` | Name and description of each tool, shown at the start of the one-shot demo |
| Task table | `show_tasks(tasks)` | Rounded table: ID, Title, Priority, Status; or `No tasks yet.` |
| Answer | `answer(markdown)` | Green panel, rendered as Markdown (bold, lists, code, tables) |
| Error | `error(message)` | Red panel titled *Something went wrong*, with a rate-limit hint when relevant |
| Help | `help_panel()` | Blue panel listing the slash commands |
| Small lines | `user_line`, `notice`, `unknown_command`, `goodbye` | Echoed question, dim status text, a hint, and the sign-off |

A whole session, as the renderers draw it:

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
You > /help
┌─ Commands ───────────────────────────────────────────────────────────────────┐
│ /tasks  show your tasks (straight from the database, no model call)          │
│ /clear  start a new conversation                                             │
│ /help   show this help                                                       │
│ /quit   leave the chat (q and exit also work)                                │
└──────────────────────────────────────────────────────────────────────────────┘
You > q
Goodbye!
```

### Status colours

| Status | Colour | Any other value |
| --- | --- | --- |
| `todo` | yellow | shown without colour |
| `in_progress` | cyan | |
| `done` | green | |

### Task ids

A UUID is long, so the table shows the **first 8 characters** (`903f8f6b`). Ids that are already
short (12 characters or fewer, such as `demo-1`) are shown whole. The tool-call lines always show
the full id the model used.

## The input line

On a real terminal the prompt (`You >`) is a `prompt_toolkit` session:

| Feature | How to use it |
| --- | --- |
| **History** | Up and Down arrows recall earlier lines. They are kept between sessions in `<data dir>/chat_history` |
| **Suggestions** | Grey ghost text offers the rest of a line you typed before; press Right arrow (or End) to accept it |
| **Command completion** | Type `/` and press Tab to complete `/tasks`, `/clear`, `/help` or `/quit` |
| **Line editing** | The usual editing keys: Home/End, Ctrl+A / Ctrl+E, Ctrl+W, and so on |
| **Hint bar** | A bottom toolbar shows the model, `/help for commands` and `Ctrl+D to quit` |
| **Leaving** | Ctrl+D (end of input) or Ctrl+C, besides `q` and `/quit` |

If the history file cannot be written (a read-only folder, for example), the chat silently keeps
history in memory for that session instead of failing.

## Rules the module follows

1. **Outside text is data, never markup.** The model's output, your input and database values are
   always wrapped in `rich.text.Text` or rendered as Markdown. A task titled `[red]oops[/red]` is
   printed as exactly that, and cannot recolour the screen or crash the renderer.
2. **Plain ASCII outside rich's own boxes.** The tool-call arrow is `->`, not a Unicode arrow, so
   it is safe on a Windows cp1252 console or a pipe. The boxes degrade to ASCII on their own.
3. **Nothing talks to the model or the server.** The module only turns values into output and reads
   a line. That is what makes it testable in a plain buffer.
4. **Every output function takes an optional `out` console.** The default is the shared `console`;
   tests pass an in-memory one.
5. **Long values are cut.** An error longer than 500 characters is shortened with `...`.

## Function reference

### Output

| Function | Arguments | Notes |
| --- | --- | --- |
| `banner(model, tool_names, out=None)` | model id, list of tool names | Prints `none` if there are no tools |
| `help_panel(out=None)` | | Lists `COMMANDS` |
| `thinking(out=None)` | | Returns a `rich` status; use `with thinking() as spinner:` and `spinner.update(...)` |
| `tool_call_line(name, args, out=None)` | tool name, argument mapping | Arguments are shown as `key=repr(value)` |
| `tools_table(tools, out=None)` | list of `(name, description)` | |
| `answer(markdown, out=None)` | Markdown text | |
| `error(message, out=None)` | text | Adds a rate-limit hint when the text contains `429` or `rate limit` (any case) |
| `unknown_command(line, out=None)` | the typed line | Shows only the first word |
| `user_line(text, out=None)` | text | Echoes `You > text` |
| `notice(text, out=None)` | text | Dim text |
| `goodbye(out=None)` | | `Goodbye!` |

### Tasks

| Function | Purpose |
| --- | --- |
| `short_id(task_id)` | First 8 characters of a long id; short ids unchanged |
| `tasks_table(tasks)` | Build the table (or a "No tasks yet." note) without printing it |
| `show_tasks(tasks, out=None)` | Print `tasks_table(tasks)` |
| `tasks_from_tool_content(content)` | Read the tasks out of a `list_tasks` tool message |

`tasks_from_tool_content` accepts a JSON string, a list of text blocks, or the structured
`{"result": [...]}` wrapper, and returns `None` for anything that is not a list of task
dictionaries. An **empty list of blocks means "no tasks"** and returns `[]` (not `None`), because
that is how the MCP adapter delivers an empty result.

### Input

| Name | Purpose |
| --- | --- |
| `normalise(line)` | Trim; lower-case only slash commands and quit words, so questions keep their case |
| `is_quit(line)` | True for `q`, `quit`, `exit`, `/q`, `/quit`, `/exit` (any case) |
| `is_command(line)` | True for a slash line that is not a quit word |
| `read_line(label="You", *, history_file=None, toolbar="")` | Async. Reads one line; raises `EOFError` on Ctrl+D and `KeyboardInterrupt` on Ctrl+C |

### Constants

| Name | Value |
| --- | --- |
| `console` | The shared `rich.console.Console` |
| `COMMANDS` | The slash commands and their descriptions |
| `QUIT_WORDS` | `q`, `quit`, `exit`, `/q`, `/quit`, `/exit` |
| `STATUS_STYLES` | Colour per status |
| `SHORT_ID_LENGTH` | `8` |
| `MAX_ERROR_LENGTH` | `500` |

## Fallbacks

![Flowchart: Fallbacks](images/terminal-ui-fallbacks.png)

| Environment | Behaviour |
| --- | --- |
| Real terminal | Full experience above |
| Piped input or redirected output (scripts, CI, tests) | Plain prompt and plain `input()`, run in a worker thread so the event loop is never blocked; no history file is written |
| Console that cannot encode box drawing (cp1252) | rich uses ASCII boxes; the chat replaces any unencodable character with `?` instead of crashing |
| Colour unwanted | `NO_COLOR=1`; forced colour with `FORCE_COLOR=1` |

You can drive the chat from a script, for example `printf 'what is on my list?\nq\n' | uv run python
src/taskpilot_mcp/langchain_client.py`. The end of the input is treated like Ctrl+D.

## Customising

| To change | Edit |
| --- | --- |
| Colours of statuses | `STATUS_STYLES` in `ui.py` |
| The commands and their help text | `COMMANDS` in `ui.py` (and handle them in `handle_command` in `langchain_client.py`) |
| How many id characters show | `SHORT_ID_LENGTH` |
| Panel colours and titles | The `Panel(...)` calls in `banner`, `answer`, `error`, `help_panel` |

When you add a command, add it to **both** places and add a test; `test_the_commands_cover_what_the_chat_handles`
in `tests/test_ui.py` exists to catch a mismatch.

## How it is tested

[`tests/test_ui.py`](../tests/test_ui.py) renders every function into an in-memory console and
checks the text. Because `prompt_toolkit` needs a real terminal, its session class is replaced by a
recording stand-in, and the tests check that it is built with the right history, completer and
suggestions. A test fixture pins the shared console to plain 80-column output so results do not
depend on the machine (CI sets `FORCE_COLOR`). See [Testing](testing.md).
