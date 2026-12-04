---
id: "000409"
title: A term spec has fixed sections
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
  - specs/.templates/TEMPLATE-term.md
scope:
  - specs/
---

# A term spec has fixed sections

The body of a term spec must have the `#` title, the rule text and then exactly these `##` sections, in this order:

| Section | Content |
| --- | --- |
| `## Synonyms` | The words that the term replaces (spec 000411). |
| `## Example` | One or more sentences that use the term. |

Reason: An agent finds what the term means and the words that it must not use in one file.

Test: `spezi check` checks the headings and their order.
