---
id: "000071"
title: spezi show prints the full text of a spec
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/commands/test_queries.py:test_show_prints_the_full_text
  - tests/commands/test_queries.py:test_resolve_and_show_stop_for_a_long_form
  - tests/commands/test_queries.py:test_show_names_a_file_that_is_no_rule
  - tests/commands/test_queries.py:test_show_at_a_ref_prints_the_text_at_the_ref
  - tests/commands/test_queries.py:test_show_at_a_ref_of_a_copy_needs_the_ref_of_the_copy
implementation:
  - src/spezi/ui/data.py
  - src/spezi/cli.py
  - src/spezi/specs/history.py
  - src/spezi/commands/queries.py
scope:
  - src/spezi/
---

# spezi show prints the full text of a spec

`spezi show <id>` must print the full text of the spec file for the short form of its ID (spec 000047). For a different form, the command must stop with the error `'<id>' names no rule`.
With `@<ref>`, the command must print the text of the spec file at this ref. For the same repository, the text comes from the local git. For a different repository, the command prints the text only when `<ref>` is the `ref` of the repository in `spezi.toml`. Else it stops with an error that names the `ref` of the copy.
When a file in `specs/` has the number of `<id>` but is no rule that can be read, the error names the file and adds `; run spezi check`.

Reason: An agent reads a rule of a copy with the same command as a rule of the project.

Test: `tests/commands/test_queries.py`.
