---
id: "000188"
title: The diagram holds no styles
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/check.py
  - src/spezi/checks/sections.py
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# The diagram holds no styles

The Mermaid block (spec 000034) must not hold styles, colors or click actions: no `style`, `classDef`, `linkStyle`, `click`, `cssClass` or `:::`. This also applies to the Mermaid block of a glossary spec (spec 000415).

Reason: Styles make the diagram unclear in dark and high contrast modes.

Test: `spezi check` checks the styles.
