---
id: "000378"
title: A write keeps the line endings of the file
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/ui/test_output.py:test_a_write_keeps_crlf
  - tests/ui/test_output.py:test_install_in_a_crlf_checkout_lists_no_file
  - tests/ui/test_output.py:test_update_in_a_crlf_checkout_has_nothing_to_update
implementation:
  - src/spezi/changes.py
scope:
  - src/spezi/
---

# A write keeps the line endings of the file

When a command of `spezi` writes a text file that exists and that has the line ending `\r\n`, the new text must have the line ending `\r\n` too. A new text that is different from the old text only in the line endings is no change (spec 000244). The file then stays as it is.

Reason: A checkout with `core.autocrlf=true` has `\r\n` in each text file. Without a real change, a command shows no changed file, and `spezi update` says `nothing to update` (spec 000351).

Test: `tests/ui/test_output.py`.
