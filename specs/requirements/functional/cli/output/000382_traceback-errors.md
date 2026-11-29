---
id: "000382"
title: Errors and warnings on a terminal look like a Python traceback
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_output.py:test_an_error_with_a_line_is_a_traceback_block
  - tests/test_output.py:test_a_warning_has_a_yellow_warning_line
  - tests/test_output.py:test_an_error_without_a_line_has_only_the_file_line
  - tests/test_output.py:test_an_error_that_stops_starts_with_the_command
  - tests/test_output.py:test_check_on_a_terminal_shows_the_block_and_raw_one_line
  - tests/test_output.py:test_a_stop_on_a_terminal_shows_the_command
implementation:
  - src/spezi/view.py
  - src/spezi/cli.py
scope:
  - src/spezi
---

# Errors and warnings on a terminal look like a Python traceback

On a terminal and without `--raw` and `--json`, spezi must show each error and each warning as a
block. The block of an error or a warning with a file and a line, `<path>:<line>: <message>`, is:

```text
  File "<path>", line <line>
    <the text of the line>
    <one ^ below each character of the text>
error: <message>
```

The text of the line has no spaces at its start and at its end. Without a line, the block has
only the `File` line and the last line. A warning has `warning:` in place of `error:`. The last
line has the color red for an error and the color yellow for a warning.

The block of an error that stops a command starts with the command:

```text
  Command "spezi <arguments>"
error: <message>
```

When the error names a file and a line, the `File` lines of the first block come after the
`Command` line.

With `--raw`, or when the output is not a terminal, each error and each warning stays one line
(spec 000238).

Reason: A person sees the place and the text of the problem at once, as in a Python traceback.
A script, the CI and an editor read one line for each problem.

Test: `tests/test_output.py`.
