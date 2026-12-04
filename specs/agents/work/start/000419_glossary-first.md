---
id: "000419"
title: An agent writes the glossary first in a new project
kind: agent
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - .claude/skills/spezi-adopt/SKILL.md
scope:
  - .
---

# An agent writes the glossary first in a new project

When the owner asks an agent to build a new project with Spezi, the agent must first write the glossary. It must write one term spec for each special word of the request. A special word has a special meaning in the project, and more than one spec or code name will use it. Then it must write the glossary specs that list these terms. One glossary spec holds at most 25 terms (spec 000037). After this, the agent writes the other specs and the code.

Reason: Each later spec and each code name then uses the same word for the same meaning.

Test: Review: the first specs of a new project are the term specs and the glossary specs.
