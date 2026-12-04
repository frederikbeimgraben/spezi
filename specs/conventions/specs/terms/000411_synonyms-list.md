---
id: "000411"
title: The synonyms are a list with one word in each item
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# The synonyms are a list with one word in each item

`## Synonyms` must hold one Markdown list. Each item must hold one word or one group of words in backticks that the term replaces, for example `` - `order` ``. A term without synonyms has the one item `- None`.

Reason: `spezi check` reads the list to find the synonyms (spec 000413).

Test: `spezi check` checks the list.
