---
id: "000088"
title: spezi lsp runs the language server
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/servers/test_lsp.py:test_the_server_shows_the_errors_of_the_project
  - tests/servers/test_lsp.py:test_the_server_checks_the_text_while_it_changes
  - tests/servers/test_lsp.py:test_the_server_finds_the_project_above_the_workspace
  - tests/servers/test_lsp.py:test_the_server_without_a_project_is_silent
  - tests/servers/test_lsp.py:test_the_hover_at_a_ref_shows_the_rule_at_the_ref
implementation:
  - src/spezi/servers/lsp.py
  - src/spezi/checks/check.py
  - src/spezi/cli.py
  - src/spezi/commands/queries.py
scope:
  - src/spezi/
---

# spezi lsp runs the language server

`spezi lsp` must run a language server on stdin and stdout. The root of the project is the nearest folder from the root of the workspace upward that holds `spezi.toml`, as for the other commands. When no folder holds `spezi.toml`, the server must run without an error. It then sends no diagnostics, no hover and no definition. The server serves the specs below `specs/`, each other Markdown file that git tracks, and the files of `code_dirs` with the suffixes of `code_suffixes` (spec 000078).

A hover over a reference with `@<ref>` must show the text of the rule at this ref, as `spezi show` gives it (spec 000071). When `spezi show` gives an error for the reference, the server sends no hover.

Reason: The editor shows the errors of the check at their line while a person writes.

Test: `tests/servers/test_lsp.py`.
