---
id: "000354"
title: spezi stops at broken block markers
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_settings.py:test_broken_markers_stop_install
  - tests/setup/test_settings.py:test_marker_error_names_the_first_marker_out_of_place
implementation:
  - src/spezi/checks/agents.py
  - src/spezi/checks/check.py
  - src/spezi/setup/install.py
scope:
  - src/spezi/
  - AGENTS.md
---

# spezi stops at broken block markers

The block markers in `AGENTS.md` (spec 000271) are correct when the file holds no marker, or one begin marker and one end marker after it. Else they are broken. With broken markers, `spezi check` and `spezi install` must show an error with the line of the first marker that is out of place. `spezi install` must not change `AGENTS.md`.

Reason: The command cannot find the end of the old block, and a change can delete the text of a person.

Test: `tests/setup/test_settings.py`.
