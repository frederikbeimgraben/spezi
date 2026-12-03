---
id: "000382"
title: An error or a warning on a terminal is a block with the message first
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_output.py:test_an_error_with_a_line_is_a_block_with_the_message_first
  - tests/ui/test_output.py:test_the_bars_of_a_block_are_in_one_column
  - tests/ui/test_output.py:test_a_warning_has_a_yellow_warning_line
  - tests/ui/test_output.py:test_an_error_without_a_line_has_only_the_file_line
  - tests/ui/test_output.py:test_each_other_part_of_a_message_is_a_note_or_a_help_line
  - tests/ui/test_output.py:test_an_empty_line_is_between_two_blocks
  - tests/ui/test_output.py:test_check_on_a_terminal_shows_the_block_and_raw_one_line
  - tests/ui/test_output.py:test_a_stop_on_a_terminal_shows_the_block_without_the_command
  - tests/ui/test_output.py:test_a_wrong_argument_on_a_terminal_shows_the_block
  - tests/ui/test_output.py:test_a_long_line_ends_with_an_ellipsis
  - tests/ui/test_output.py:test_a_semicolon_in_quotes_does_not_split_the_message
  - tests/checks/test_check.py:test_a_path_with_a_line_break_stands_in_quotes
implementation:
  - src/spezi/ui/view.py
  - src/spezi/specs/project.py
  - src/spezi/ui/data.py
  - src/spezi/cli.py
scope:
  - src/spezi
---

# An error or a warning on a terminal is a block with the message first

On a terminal and without `--raw` and `--json`, spezi must show each error and each warning as a block. The block of an error with a file and a line, `<path>:<line>: <message>`, is:

```text
error: <message>
  --> <path>:<line>
   |
 8 | <the text of the line>
   | <one ^ below each character of the text>
```

The number before the `|` is the line. It has one space before it. The `|` of the three lines is in the same column. The `-->` starts one column to the left of the `|`. The text of the line has no spaces at its start and at its end. When the text is wider than the terminal, the block shows only its start, with `…` as the last character, and the `^` only below this part.

Some paths stand in the quotes of Python, for example `'specs/a\nb.md'`. These are the paths with `: `, with a quote at their start or with a control character, such as a line break. This is also so with `--raw`. In JSON, `file` holds the path without the quotes.

Without a line, the block has only the first line and the line `  --> <path>`. Without a file, the block has only the first line. A warning has `warning:` in place of `error:`. The first line has the color red for an error and the color yellow for a warning. An empty line is between two blocks.

A message can have more than one part. The text `; ` is between two parts. A `; ` in a value in quotes does not separate two parts. The first part is the message of the first line. Each other part is one line at the end of the block:

```text
error: no spezi.toml here or above
  = help: run spezi init
```

```text
error: cancelled
  = note: no file changed
```

The line has `help` when the part starts with one of these words: `add`, `change`, `fix`, `give`, `pass`, `run`, `set`, `switch`, `take`, `use`. All other parts have `note`. The `=` is in the column of the `|`. Without a line, the `=` has two spaces before it.

An error that stops a command has the same block. The block does not show the command. A wrong argument on the command line also has this block, after the usage and with the exit code 2.

With `--raw`, or when the output is not a terminal, each error and each warning stays one line with all its parts (spec 000238).

Reason: A person reads the message first and then sees the place and the text of the problem, as in the messages of cargo. A part of its own line tells the person what occurred or what to do.
A script, the CI and an editor read one line for each problem.

Test: `tests/ui/test_output.py`.
