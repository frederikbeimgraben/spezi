---
id: "000244"
title: A write with the same content is no change
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/ui/test_output.py:test_a_write_with_the_same_content_is_no_change
  - tests/ui/test_output.py:test_install_does_not_write_a_file_with_the_same_content
  - tests/ui/test_output.py:test_a_file_with_its_first_content_again_is_no_change
  - tests/ui/test_output.py:test_a_file_deleted_and_written_again_is_no_change
implementation:
  - src/spezi/changes.py
  - src/spezi/cli.py
  - src/spezi/ui/view.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# A write with the same content is no change

A write with the same content must not go to the list of changed files (spec 000077). The command must not write the file again.

Reason: A second run of a command that changes nothing shows an empty list. A file that is not written keeps its time of change, and a command that changes nothing works on a read-only file.

Test: `tests/ui/test_output.py`.
