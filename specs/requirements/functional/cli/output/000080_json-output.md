---
id: "000080"
title: spezi prints its data as JSON
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_json.py:test_list_and_resolve_give_rules
  - tests/ui/test_json.py:test_show_gives_meta_and_body
  - tests/ui/test_json.py:test_the_option_can_stand_before_the_command
implementation:
  - src/spezi/ui/data.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# spezi prints its data as JSON

With the option `--json`, each command of `spezi` except `mcp` and `lsp` must print its data as JSON, indented with two spaces, also on a terminal. The option can stand before or after the command.

| Command | JSON |
| --- | --- |
| `list`, `search` | A list with one rule object for each line (spec 000229). |
| `resolve` | The rule object. |
| `show` | `path`, `meta` with the front matter as an object, and `body` with the text after the front matter. |
| `check` | `specs` with the count of the rules of the project, `upstream` with the count of the rules of the copies (spec 000214), `errors`, `warnings` (spec 000093), and `changed` (spec 000077). |
| `init`, `install`, `update`, `add`, `configure`, `remove`, `new`, `setup-ide` | `message`, `hints`, `check` with `specs`, `upstream`, `errors` and `warnings` or `null`, and `changed`. |

The option `--raw` can also stand before or after the command. A command line with `--raw` and `--json` is an error. A command line with one of them and `mcp` or `lsp` is also an error.

Reason: A script reads every command in the same way, without parsing text.

Test: `tests/ui/test_json.py`.
