---
id: "000320"
title: The summary shows the answers or the changes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
implementation:
  - src/spezi/ui/ask.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/review.py
  - src/spezi/cli.py
scope:
  - src/spezi/
---

# The summary shows the answers or the changes

The summary before `Run?` (spec 000319, 000350) must show:

| Command | Summary |
| --- | --- |
| `spezi init` | The answers, the copies and the changed files (spec 000368). |
| `spezi add`, `spezi update` | One part for each repository (spec 000352), then the changed files (spec 000353). |

Reason: The person sees which rules and files change before they change.

Test: Review.
