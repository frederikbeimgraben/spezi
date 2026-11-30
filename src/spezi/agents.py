"""Write the rules for agents to a block in `AGENTS.md` (spec 000079).

The block holds the A and W rules with the status `approved`. The text outside the block stays
as the person wrote it. `CLAUDE.md` imports `AGENTS.md` with the line `@AGENTS.md`.
"""

from __future__ import annotations

import re
from pathlib import Path

from spezi.changes import write_text
from spezi.index import row
from spezi.project import Spec, Status

AGENTS = "AGENTS.md"
CLAUDE = "CLAUDE.md"
IMPORT = "@AGENTS.md"
BEGIN = "<!-- spezi:begin (written by spezi install, do not edit) -->"
OLD_BEGIN = "<!-- specs:begin (written by specs check --write, do not edit) -->"
END = "<!-- spezi:end -->"
BLOCK = re.compile(
    rf"^(?:{re.escape(BEGIN)}|{re.escape(OLD_BEGIN)})\n.*?^{re.escape(END)}\n?",
    re.MULTILINE | re.DOTALL,
)
PREFIXES = frozenset({"A", "W"})
_MARKERS = {BEGIN: "begin", OLD_BEGIN: "begin", END: "end"}
_ORDER = ("begin", "end")
_PREAMBLE = (
    "## Rules for agents",
    "",
    "The rules for agents (A) and the workflow rules (W) that apply to this project. Before a",
    "task, read each rule in this table that applies to the task. A rule wins over other text",
    "in this file. The ID links to the rule.",
)


def _rules(specs: tuple[Spec, ...]) -> tuple[Spec, ...]:
    """Return the approved A and W rules of a list of specs.

    Args:
        specs: The specs.

    Returns:
        The rules.
    """
    return tuple(s for s in specs if s.prefix in PREFIXES and s.status == Status.APPROVED)


def block(specs: tuple[Spec, ...], upstream: tuple[Spec, ...]) -> str:
    """Return the block with the rules for agents, with its marker lines.

    Args:
        specs: The specs of the project.
        upstream: The specs of the copies that apply.

    Returns:
        The block.
    """
    rules = (
        *sorted(_rules(specs), key=lambda s: s.full_id),
        *sorted(_rules(upstream), key=lambda s: s.order),
    )
    return "\n".join(
        (
            BEGIN,
            *_PREAMBLE,
            "",
            *(
                ("| ID | Title | Status |", "| --- | --- | --- |", *(row(s) for s in rules))
                if rules
                else ("No rules.",)
            ),
            END,
            "",
        )
    )


def marker_error(text: str | None) -> str | None:
    """Return the error of broken block markers, or None when they are correct (spec 000354).

    Args:
        text: The text of `AGENTS.md`, or None when it does not exist.

    Returns:
        The error as `AGENTS.md:<line>: <message>`, with the line of the first marker that is
        out of place, or None.
    """
    markers = tuple(
        (n, _MARKERS[line.rstrip()])
        for n, line in enumerate((text or "").splitlines(), 1)
        if line.rstrip() in _MARKERS
    )
    kinds = tuple(kind for _, kind in markers)
    wrong = next(
        (i for i, kind in enumerate(kinds) if i >= len(_ORDER) or kind != _ORDER[i]),
        0 if len(kinds) == 1 else None,
    )
    return (
        None
        if wrong is None
        else (
            f"{AGENTS}:{markers[wrong][0]}: the block needs one begin marker and one end marker"
            " after it; fix the markers (000354)"
        )
    )


def merge(current: str | None, new: str) -> str:
    """Return the text of `AGENTS.md` with the new block.

    Args:
        current: The text of the file, or None when it does not exist.
        new: The block.

    Returns:
        The new text of the file.
    """
    match current:
        case None:
            return new
        case str() if BLOCK.search(current):
            return BLOCK.sub(lambda _: new, current, count=1)
        case _:
            return f"{current.rstrip()}\n\n{new}" if current.strip() else new


def claude_import(root: Path) -> tuple[str, ...]:
    """Create `CLAUDE.md` with the import of `AGENTS.md` when it does not exist.

    Args:
        root: The root of the project.

    Returns:
        The hints: the line to add when `CLAUDE.md` exists without the import.
    """
    path = root / CLAUDE
    match path.exists():
        case False:
            write_text(path, f"{IMPORT}\n")
            return ()
        case True if IMPORT in path.read_text(encoding="utf-8").splitlines() or (
            (root / AGENTS).exists() and (root / AGENTS).resolve() == path.resolve()
        ):
            return ()
        case True:
            return (f"hint: add the line {IMPORT} to {CLAUDE} to load the rules for agents",)
