---
id: "000417"
title: The terms table names term specs with their titles
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# The terms table names term specs with their titles

`## Terms` must hold one table with the columns `Term` and `Spec`. Each row must name one term spec as `(spec <number>)` in `Spec`. `Term` must be the title of this term spec.

Reason: The glossary lists the definitions and holds none of its own. So each definition is in one place only, and the glossary cannot show a different name.

Test: `spezi check` gives an error for a row with a spec that is not a term spec, or with a different title.
