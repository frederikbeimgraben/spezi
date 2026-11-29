---
id: "000244"
title: A write with the same content is no change
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_output.py:test_a_write_with_the_same_content_is_no_change
  - tests/test_output.py:test_install_does_not_write_a_file_with_the_same_content
implementation:
  - src/spezi/changes.py
  - src/spezi/cli.py
  - src/spezi/view.py
  - src/spezi/mcp_server.py
scope:
  - src/spezi/
---

# A write with the same content is no change

A write with the same content must not go to the list of changed files (spec 000077). The
file must then stay as it is: the command must not write it again.

Reason: A second run of a command that changes nothing shows an empty list. A file that is not
written keeps its time of change, and a command that changes nothing works on a read-only file.

Test: `tests/test_output.py`.
