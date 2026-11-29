---
id: "000385"
title: Without git, spezi check reads all Markdown files
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_check.py:test_check_without_git_reads_all_markdown_files
implementation:
  - src/spezi/refs.py
  - src/spezi/cli.py
scope:
  - src/spezi
---

# Without git, spezi check reads all Markdown files

Without git in `PATH`, `spezi check` and `spezi install` must check the references to rules
(spec 000210) in each Markdown file of the project outside a hidden folder. A hidden
folder has a name that starts with `.`. The command must write this note to stderr:

`git not found; checked all Markdown files`

The note is no warning, and the summary line does not count it (spec 000065).

Reason: Without git, the check found no Markdown file and showed 0 errors. A wrong reference
stayed hidden. This occurs after an installation with pip, because the Nix package brings git.

Test: `tests/test_check.py`.
