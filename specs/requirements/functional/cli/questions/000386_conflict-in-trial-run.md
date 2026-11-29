---
id: "000386"
title: A conflict in the trial run stops before Run?
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/test_transitive.py:test_a_conflict_in_the_trial_run_stops_before_run
implementation:
  - src/spezi/cli.py
scope:
  - src/spezi
---

# A conflict in the trial run stops before Run?

When the trial run of `spezi add` or `spezi update` (spec 000349) gives two commits of one
transitive upstream (spec 000180), the command must stop before `Run?`. This applies also with
`-y`. The command must not change a file. It shows the conflict, the hint to add a table
(spec 000092) and `no file changed`, and gives exit code 1.

Reason: The summary did not show the conflict. Only after `Run?` did the check show the error,
and `spezi update -r -y` wrote the conflict into the project.

Test: `tests/test_transitive.py`.
