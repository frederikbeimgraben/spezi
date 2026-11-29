---
id: "000355"
title: The trial copy holds the content behind a link
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-11-29
implementation: null
scope:
  - src/spezi/
---

# The trial copy holds the content behind a link

For a symbolic link in the project, the temporary copy of `spezi update` and `spezi add`
(spec 000349) must hold the files behind the link, and not the link. Only after the answer yes
to `Run?` (spec 000350), the command writes the changes through the link.

Reason: The trial run must not change a file of the project, also not a file behind a link.

Test: `tests/test_trial.py`.
