---
id: "000412"
title: Each term is in a glossary
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# Each term is in a glossary

Each term spec with `status: draft` or `approved` must have a row in `## Terms` of at least one glossary spec with `status: draft` or `approved` (spec 000417).

Reason: A reader finds each term from a glossary, and no term is lost.

Test: `spezi check` gives an error for each term spec without a glossary spec.
