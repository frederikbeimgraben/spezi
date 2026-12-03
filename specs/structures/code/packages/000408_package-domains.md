---
id: "000408"
title: The package spezi has one subpackage for each domain
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
diagram: component
implementation:
  - src/spezi/
scope:
  - src/spezi/
---

# The package spezi has one subpackage for each domain

Each module of the package `spezi` must be in the subpackage of its domain in this diagram. Only `__init__.py`, `__main__.py`, `cli.py`, `changes.py`, `errors.py` and `version.py` stay directly in `src/spezi/`. An arrow shows that the modules of a package import modules of the other package.

## Diagram

```mermaid
flowchart TD
  spezi[spezi] -->|runs the commands of| commands[commands]
  spezi -->|starts| servers[servers]
  spezi -->|installs and updates with| setup[setup]
  spezi -->|shows the output with| ui[ui]
  servers -->|answers with| commands
  servers -->|writes with| setup
  commands -->|asks with| ui
  commands -->|changes the settings with| setup
  commands -->|checks with| checks[checks]
  setup -->|asks with| ui
  setup -->|writes the agent block with| checks
  ui -->|counts the errors of| checks
  checks -->|reads the lock with| setup
  checks -->|reads| specs[specs]
  setup -->|reads| specs
  ui -->|reads| specs
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `spezi` | src/spezi/ | The command line `cli.py`, the record of the changed files `changes.py`, the base exception `errors.py`, the version `version.py` and the data of the kit `data/`. |
| `specs` | src/spezi/specs/ | The layout of a project and its specs: `project.py`, `refs.py`, `history.py` and `cite.py`. |
| `checks` | src/spezi/checks/ | The command `check` and the files that it writes: `check.py`, `context.py`, `sections.py`, `ste.py`, `breaks.py`, `index.py` and `agents.py`. |
| `setup` | src/spezi/setup/ | The commands that install, add, update and remove a copy, and their files: `kit.py`, `install.py`, `lock.py`, `transitive.py`, `known.py`, `review.py`, `trial.py`, `settings.py`, `devshell.py`, `ide.py`, `start.py` and `migrations/`. |
| `commands` | src/spezi/commands/ | The commands that the command line and the MCP server share: `new.py`, `queries.py` and `configure.py`. |
| `ui` | src/spezi/ui/ | The output and the questions on a terminal and in JSON: `view.py`, `ask.py`, `spinner.py` and `data.py`. |
| `servers` | src/spezi/servers/ | The language server `lsp.py` and the MCP server `mcp_server.py`. |

Reason: The folder of a module tells its domain. A person finds the code of a command fast, and a large package does not stay flat (spec github.com/frederikbeimgraben/spezi-python:000008).

Test: A review compares the modules in each folder below `src/spezi/` with the table.
