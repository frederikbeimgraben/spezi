---
id: "000414"
title: A glossary spec has fixed sections
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
  - specs/.templates/TEMPLATE-glossary.md
scope:
  - specs/
---

# A glossary spec has fixed sections

The body of a glossary spec must have the `#` title, the rule text and then exactly these `##` sections, in this order:

| Section | Content |
| --- | --- |
| `## Diagram` | One Mermaid flowchart of the relations between the terms (spec 000415). |
| `## Terms` | One table with one row for each term (spec 000417). |

Reason: The reader sees the relations of the terms first, then finds each term in the table.

Test: `spezi check` checks the headings and their order.
