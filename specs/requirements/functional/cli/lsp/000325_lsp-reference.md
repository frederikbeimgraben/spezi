---
id: "000325"
title: A reference in the editor is a rule ID or a spec reference
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/servers/test_lsp.py:test_the_hover_shows_the_rule
  - tests/servers/test_lsp.py:test_the_definition_opens_the_spec
  - tests/servers/test_lsp.py:test_the_link_marks_the_reference_in_the_code
implementation:
  - src/spezi/servers/lsp.py
  - src/spezi/checks/check.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# A reference in the editor is a rule ID or a spec reference

For the language server (spec 000088), a reference in a front matter must be a rule ID in the short form (spec 000047). In each other text, a reference must be an item of a `(spec ...)` reference (spec 000017).

Reason: The hover and the definition (spec 000326, 000327) find the same references as the check.

Test: `tests/servers/test_lsp.py`.
