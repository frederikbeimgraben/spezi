---
id: "000389"
title: The program does not break a long line
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_output.py:test_the_program_does_not_break_a_long_line
  - tests/ui/test_output.py:test_show_and_list_keep_each_line_whole_in_a_narrow_terminal
implementation:
  - src/spezi/ui/view.py
  - src/spezi/cli.py
scope:
  - src/spezi
---

# The program does not break a long line

In the formatted output (spec 000076), the program must write each line in one piece. This applies also to a line that is wider than the terminal. The terminal breaks the line.

Reason: A line of an error or of a warning starts with `<path>:<line>:` (spec 000215). When the program breaks the line, the second part has no path. An editor or a terminal then does not find the place, and a copy of the line gives two lines.

Test: `tests/ui/test_output.py`.
