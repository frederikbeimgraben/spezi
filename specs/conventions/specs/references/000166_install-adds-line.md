---
id: "000166"
title: spezi install adds the line to gitattributes
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
tests:
  - tests/setup/test_install.py:test_install_adds_the_line_to_gitattributes
implementation:
  - src/spezi/changes.py
  - src/spezi/checks/check.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/install.py
scope:
  - specs/
---

# spezi install adds the line to gitattributes

`spezi install` must add the line `specs/.upstream/** -text` (spec 000165) when it is missing. It must not change the other lines of `.gitattributes`.

Reason: A project gets the line without work by hand, and its own lines stay.

Test: `tests/setup/test_install.py`.
