"""The command that starts this program again, for the entries of the servers (spec 000377)."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from spezi.specs.project import KIT_REPO

NIX_STORE = Path("/nix/store")
_MODULE = "__main__.py"


def start_command(commit: str | None) -> tuple[str, ...]:
    """Return the words of the command that starts this program in the way it started.

    Args:
        commit: The kit commit of `spezi.lock`, or None.

    Returns:
        `spezi` for the program `spezi` on `PATH`, `nix run` of the kit at `commit` for a
        program below `/nix/store/`, else the absolute path of the program. A program that
        runs as a module of Python gives `spezi`.
    """
    started = _program()
    found = shutil.which("spezi", path=_user_path())
    same = found is not None and Path(found).resolve() == started.resolve()
    store = started.resolve().is_relative_to(NIX_STORE)
    match started.name == _MODULE or same, store and commit is not None:
        case True, _:
            return ("spezi",)
        case False, True:
            return ("nix", "run", f"github:{KIT_REPO.split('/', 1)[1]}/{commit}", "--")
        case False, False:
            return (str(started),)


def _program() -> Path:
    """Return the absolute path of the program that runs.

    Returns:
        The path of the executable for a binary of PyInstaller, whose first argument is only the
        name that the person typed, else the absolute path of the first argument.
    """
    return Path(sys.executable) if hasattr(sys, "frozen") else Path(sys.argv[0]).absolute()


def _user_path() -> str:
    """Return `PATH` without the folders below `/nix/store/`.

    Returns:
        The folders of `PATH` that stay after the program ends.
    """
    return os.pathsep.join(
        folder
        for folder in os.environ.get("PATH", "").split(os.pathsep)
        if not Path(folder).is_relative_to(NIX_STORE)
    )
