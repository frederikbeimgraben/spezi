---
id: "000377"
title: The entries of the servers use the way the program started
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
tests:
  - tests/setup/test_install.py:test_start_command_is_spezi_for_the_program_on_path
  - tests/setup/test_install.py:test_start_command_is_nix_run_for_a_program_in_the_store
  - tests/setup/test_install.py:test_start_command_skips_the_store_on_path
  - tests/setup/test_install.py:test_start_command_is_the_path_of_a_different_program
  - tests/setup/test_install.py:test_start_command_is_the_path_of_a_program_with_a_different_name
  - tests/setup/test_install.py:test_start_command_is_spezi_for_a_module_of_python
  - tests/setup/test_install.py:test_start_command_is_spezi_for_a_binary_on_path
  - tests/setup/test_install.py:test_start_command_is_the_path_of_a_binary_with_a_release_name_on_path
implementation:
  - src/spezi/setup/ide.py
  - src/spezi/setup/kit.py
  - src/spezi/setup/start.py
scope:
  - src/spezi/
---

# The entries of the servers use the way the program started

The entry `spezi` in `.mcp.json` (spec 000066) and `server.json` (spec 000331) must start the program in the same way as the command that writes them:

| The program that runs | Command of the entry |
| --- | --- |
| It is the program `spezi` on `PATH`. | `spezi` |
| It is below `/nix/store/` and it is not the program `spezi` on `PATH`. | `nix run github:frederikbeimgraben/spezi/<commit> --`, with the kit commit of `spezi.lock` |
| It is a different program. | The absolute path of the program |
| It runs as a module of Python, `python -m spezi`. | `spezi` |

The search for the program `spezi` on `PATH` skips each folder below `/nix/store/`. The wrapper of the Nix package and `nix shell` put such folders on `PATH` only for a short time.

The program of a binary of PyInstaller is its executable file, also when the person starts it with its name from `PATH`.

The words `mcp` or `lsp` follow the command. In the kit itself, the entry in `.mcp.json` stays `nix run . -- mcp` (spec 000083).

Reason: The program runs on each common Linux distribution, also without Nix. A path below `/nix/store/` can go away after a garbage collection.

Test: `tests/setup/test_install.py`.
