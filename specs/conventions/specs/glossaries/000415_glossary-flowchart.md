---
id: "000415"
title: The glossary diagram is one Mermaid flowchart
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# The glossary diagram is one Mermaid flowchart

`## Diagram` of a glossary spec must hold exactly one fenced code block with the language `mermaid`. The first line of the block must start with `flowchart`.

Reason: A flowchart shows the relations between words as arrows with text. It stays apart from the UML diagrams of the structure specs.

Test: `spezi check` checks the block and its first line.
