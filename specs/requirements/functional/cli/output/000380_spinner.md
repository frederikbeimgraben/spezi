---
id: "000380"
title: A spinner shows each network step of git
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/kit.py
scope:
  - src/spezi
---

# A spinner shows each network step of git

While git reads from a remote repository, spezi must show a spinner and the step on one line of
stderr. spezi must show the spinner only when stderr is a terminal and the command has no `--raw`
and no `--json`.

The steps and their text:

| Step | Text |
| --- | --- |
| Fetch the files of a ref | `fetching <repo> <ref>` |
| Fetch the history of a ref | `reading the history of <repo> <ref>` |
| Fetch the history of the kit | `reading the history of <kit repo>` |
| Read the tags | `reading the tags of <repo>` |
| Read the default branch | `reading the default branch of <repo>` |
| Find out if a repository exists | `looking for <repo>` |

The spinner must show these frames in turn:

| Encoding of stderr | Frames | Time of one frame |
| --- | --- | --- |
| UTF-8 | `⠋` `⠙` `⠹` `⠸` `⠼` `⠴` `⠦` `⠧` `⠇` `⠏` | 80 ms |
| Not UTF-8 | `-` `\` `\|` `/` | 130 ms |

The line has the form `<symbol> <text>`.

The spinner must show its first frame only 200 ms after the start of the step. When the step
ends, spezi must erase the line of the spinner. Before spezi writes another line to the
terminal, it must erase the line of the spinner. After that line, it must show the spinner again.

Reason: A fetch can take some seconds. The person sees what spezi does and that it did not stop.
npm shows its progress in the same way. A short step shows no spinner, and the output stays the
same as without a terminal.

Test: `tests/test_kit.py`.
