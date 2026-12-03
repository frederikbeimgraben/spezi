---
id: "000368"
title: The summary of spezi init shows a table of the answers
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_known.py:test_init_adds_the_chosen_known_repository
  - tests/ui/test_questions.py:test_init_summary_shows_the_settings_table
implementation:
  - src/spezi/cli.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
scope:
  - src/spezi/
---

# The summary of spezi init shows a table of the answers

The summary of `spezi init` before `Run?` (spec 000319) must have three parts. An empty line must separate the parts.

The first part is the line `Settings:`. Below it, each answer (spec 000316) has one line. The line holds two spaces, the name, and then the value. The values must start in one column.

| Name | Value |
| --- | --- |
| `forge` | The forge, or `-` without a forge |
| `base_ref` | The base branch |
| `code_dirs` | The folders, separated by `, `, or `-` |
| `code_suffixes` | The file types, separated by `, `, or `-` |
| `repo` | The full name of the project, or `-` |
| `repositories` | The known repositories to add (spec 000316), separated by `, `, or `-` |
| `features` | The switches that are on, separated by `, `. When a switch is off, `(off: <switches>)` follows. |
| `login` | Only with a login: the login and `(git config --local <key>)` |
| `line` | One line for each file that gets its missing line: `<line> to <file>` |

The second part has one line for each copy below `specs/.upstream/`. The line for the kit and for each chosen repository is `<repo>: <ref> (<commit>), <count> rules`. The line for a transitive upstream is `<repo>: <commit>, <count> rules via <direct>`. `<commit>` is the first 12 characters of the commit. `<count>` is the number of rules in the copy.

The third part is the list of the changed files (spec 000353).

Reason: All rules of a new copy are new. A list of each rule makes the files hard to find.

Test: `tests/ui/test_questions.py`.
