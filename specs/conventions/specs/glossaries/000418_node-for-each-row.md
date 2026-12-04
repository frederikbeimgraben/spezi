---
id: "000418"
title: Each node of the glossary diagram has a row
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# Each node of the glossary diagram has a row

Each node of the glossary diagram (spec 000415) must have a row in `## Terms` with its label in `Term`. Each row of `## Terms` must have a node with its `Term` as label. The label of a node is the text in its brackets, or its ID when it has no brackets.

Reason: The diagram and the table show the same terms, so the check finds each node without a definition.

Test: `spezi check` compares the nodes and the rows.
