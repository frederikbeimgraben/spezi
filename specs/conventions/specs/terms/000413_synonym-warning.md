---
id: "000413"
title: A synonym in a spec gives a warning
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# A synonym in a spec gives a warning

`spezi check` must give a warning when a spec uses a word of `## Synonyms` of a term spec. The warning must name the term. The check compares whole words and ignores upper and lower case. It does not read fenced code blocks, the term spec itself and the glossary specs.

Reason: The project uses one word for one meaning. A synonym can have a different correct meaning in a sentence, so it is no error.

Test: `spezi check` gives a warning for a synonym.
