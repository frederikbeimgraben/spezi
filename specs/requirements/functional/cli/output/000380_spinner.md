---
id: "000380"
title: A spinner shows each network step of git
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/ui/test_spinner.py:test_the_frames_are_braille_with_utf8_and_ascii_without
  - tests/ui/test_spinner.py:test_a_long_step_shows_the_text_and_erases_the_line
  - tests/ui/test_spinner.py:test_a_wide_text_ends_with_an_ellipsis
  - tests/ui/test_spinner.py:test_a_short_step_shows_nothing
  - tests/ui/test_spinner.py:test_a_command_without_the_spinner_writes_nothing
  - tests/ui/test_spinner.py:test_the_spinner_shows_only_on_a_terminal_without_raw_and_json
  - tests/ui/test_spinner.py:test_the_spinner_stops_before_the_history_of_the_kit_is_used
implementation:
  - src/spezi/ui/spinner.py
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
scope:
  - src/spezi
---

# A spinner shows each network step of git

While git reads from a remote repository, spezi must show a spinner and the step on one line of stderr. spezi must show the spinner only when stderr is a terminal and the command has no `--raw` and no `--json`.

The steps and their text:

| Step | Text |
| --- | --- |
| Fetch the files of a ref | `fetching <repo> <ref>` |
| Fetch the history of a ref | `reading the history of <repo> <ref>` |
| Fetch the history of the kit | `reading the history of <kit repo>` |
| Read the tags | `reading the tags of <repo>` |
| Read the default branch | `reading the default branch of <repo>` |

The spinner must show these frames in turn:

| Encoding of stderr | Frames | Time of one frame |
| --- | --- | --- |
| UTF-8 | `⠋` `⠙` `⠹` `⠸` `⠼` `⠴` `⠦` `⠧` `⠇` `⠏` | 80 ms |
| Not UTF-8 | `-` `\` `\|` `/` | 130 ms |

The line has the form `<symbol> <text>`.

The line must be shorter than the width of the terminal, so that it stays one line. spezi must cut a longer text at the end and end the line with `…`. When stderr does not use UTF-8, the line ends with `...`.

The spinner must show its first frame only 200 ms after the start of the step. When the step ends, spezi must erase the line of the spinner. Before spezi writes another line to the terminal, it must erase the line of the spinner. After that line, it must show the spinner again.

Reason: A fetch can take some seconds. The person sees what spezi does and that it did not stop.
npm shows its progress in the same way. A short step shows no spinner, and the output stays the same as without a terminal.

Test: `tests/ui/test_spinner.py`.
