---
id: "000416"
title: Each arrow of the glossary diagram has a label
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/spezi/checks/glossary.py
scope:
  - specs/
---

# Each arrow of the glossary diagram has a label

Each arrow of the glossary diagram (spec 000415) must have a label that names the relation, for example `Customer -- places --> Order`.

Reason: An arrow without a label does not tell how two terms relate.

Test: `spezi check` gives an error for each arrow without a label.
