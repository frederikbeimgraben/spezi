---
id: "000310"
title: spezi remove stops for the kit and for an unknown repository
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-29
tests:
  - tests/setup/test_transitive.py:test_remove_of_a_transitive_upstream_names_its_direct_upstream
  - tests/commands/test_configure.py:test_remove_stops_for_the_kit
implementation:
  - src/spezi/setup/kit.py
  - src/spezi/cli.py
  - src/spezi/servers/mcp_server.py
scope:
  - src/spezi/
---

# spezi remove stops for the kit and for an unknown repository

`spezi remove` must stop with an error and change no file when `<repo>` is the kit or is not in `spezi.toml`.

When `<repo>` is only in a list `transitive` (spec 000092), the error must name its direct upstreams, in this form:

`<repo> is a transitive upstream of <direct>, ...; remove <repo> from its list transitive`

Reason: The project needs the templates and the migrations of the kit. The copy of a transitive upstream comes from its direct upstream, and the error tells this.

Test: `tests/commands/test_configure.py`.
