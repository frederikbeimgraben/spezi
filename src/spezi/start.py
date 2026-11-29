"""The command that starts this program again, for the entries of the servers (spec 000377)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from spezi.project import KIT_REPO

NIX_STORE = Path("/nix/store")
_PROGRAMS = frozenset({"spezi", "specs"})


def start_command(commit: str | None) -> tuple[str, ...]:
    """Return the words of the command that starts this program in the way it started.

    Args:
        commit: The kit commit of `spezi.lock`, or None.

    Returns:
        `spezi` for the program `spezi` on `PATH`, `nix run` of the kit at `commit` for a
        program below `/nix/store/`, else the absolute path of the program. A program that
        runs as a module of Python gives `spezi`.
    """
    started = Path(sys.argv[0]).absolute()
    found = shutil.which("spezi")
    same = found is not None and Path(found).resolve() == started.resolve()
    store = started.resolve().is_relative_to(NIX_STORE)
    match started.name in _PROGRAMS, same, store and commit is not None:
        case True, False, True:
            return ("nix", "run", f"github:{KIT_REPO.split('/', 1)[1]}/{commit}", "--")
        case True, False, False:
            return (str(started),)
        case _:
            return ("spezi",)
