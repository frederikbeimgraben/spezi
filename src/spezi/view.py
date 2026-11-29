"""The formatted output of the command `spezi` for a terminal (spec 000076)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from spezi.changes import MIGRATED, REPO_LINE, Mark
from spezi.check import Count, summary
from spezi.project import Spec, Status

_STATUS_STYLE: Mapping[Status, str] = {
    Status.APPROVED: "green",
    Status.DRAFT: "yellow",
    Status.REPLACED: "dim",
    Status.REMOVED: "dim strike",
}

_MARK_STYLE: Mapping[Mark, str] = {
    Mark.ADDED: "green",
    Mark.MODIFIED: "yellow",
    Mark.DELETED: "red",
}


def console() -> Console:
    """Return the console of stdout."""
    return Console(highlight=False, soft_wrap=True)


def table(specs: Iterable[Spec]) -> Table:
    """Return a table of rules: kind letter, short form, status and title (spec 000072).

    Args:
        specs: The rules.

    Returns:
        The table.
    """
    grid = Table(box=None, header_style="bold", pad_edge=False)
    for name, style in (("Kind", "bold cyan"), ("ID", "bold"), ("Status", ""), ("Title", "")):
        grid.add_column(name, style=style, no_wrap=name != "Title")
    for spec in specs:
        grid.add_row(
            spec.prefix,
            spec.short,
            Text(spec.status or "", style=_STATUS_STYLE[spec.status] if spec.status else ""),
            spec.title,
        )
    return grid


def spec_text(text: str) -> Group:
    """Return the front matter as YAML and the body as Markdown.

    Args:
        text: The text of a spec file.

    Returns:
        The two parts.
    """
    _, head, body = text.split("---\n", 2) if text.startswith("---\n") else ("", "", text)
    return Group(
        *((Panel(Syntax(head.rstrip(), "yaml", background_color="default")),) if head else ()),
        Markdown(body),
    )


def report(count: Count, errors: tuple[str, ...], warnings: tuple[str, ...], root: Path) -> Group:
    """Return a block for each error and warning, and a summary (spec 000076, 000382).

    Args:
        count: The counts of the rules of the project and of the copies.
        errors: The errors.
        warnings: The warnings (spec 000093).
        root: The root of the project, the base of the paths.

    Returns:
        The report. The summary is green without errors and warnings, yellow with only
        warnings, else red.
    """
    mark, style = _summary_mark(errors, warnings)
    return Group(
        *(problem(e, root, warning=False) for e in errors),
        *(problem(w, root, warning=True) for w in warnings),
        Text(f"{mark} {summary(count, errors, warnings)}", style=style),
    )


_AT_LINE = re.compile(r"(?P<path>[^:\s][^:\n]*):(?P<line>[0-9]+): (?P<message>.*)", re.DOTALL)
"""An error or a warning with a file and a line."""

_AT_FILE = re.compile(r"(?P<path>[^:\s][^:\n]*): (?P<message>.*)", re.DOTALL)
"""An error or a warning that can start with a file."""


def _place(text: str, root: Path) -> tuple[str | None, int | None, str]:
    """Split an error or a warning into its file, its line and its message.

    Args:
        text: The error or the warning.
        root: The base of a relative path.

    Returns:
        The path or None, the line or None, and the message.
    """
    at_line, at_file = _AT_LINE.fullmatch(text), _AT_FILE.fullmatch(text)
    match at_line, at_file:
        case re.Match(), _:
            return at_line["path"], int(at_line["line"]), at_line["message"]
        case None, re.Match() if (root / at_file["path"]).is_file():
            return at_file["path"], None, at_file["message"]
        case _:
            return None, None, text


def _line_text(path: Path, number: int) -> str:
    """Return the text of one line of a file without spaces at its ends.

    Args:
        path: The file.
        number: The number of the line, from 1.

    Returns:
        The text, or empty when the file has no such line or cannot be read.
    """
    try:
        found = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    return found[number - 1].strip() if 0 < number <= len(found) else ""


def file_lines(text: str, root: Path) -> tuple[tuple[str, ...], str]:
    """Return the `File` lines of an error or a warning, and its message (spec 000382).

    Args:
        text: The error or the warning.
        root: The base of a relative path.

    Returns:
        The `File` line, the text of the line and the line of `^`, or none without a file, and
        the message.
    """
    path, number, message = _place(text, root)
    code = "" if path is None or number is None else _line_text(root / path, number)
    head = (
        ()
        if path is None
        else (f'  File "{path}"' + ("" if number is None else f", line {number}"),)
    )
    body = (f"    {code}", f"    {'^' * len(code)}") if code else ()
    return (*head, *body), message


def problem(text: str, root: Path, *, warning: bool) -> Text:
    """Return the block of an error or a warning, as in a Python traceback (spec 000382).

    Args:
        text: The error or the warning.
        root: The base of a relative path.
        warning: True for a warning.

    Returns:
        The block. The last line is red for an error and yellow for a warning.
    """
    lines, message = file_lines(text, root)
    kind, style = ("warning", "yellow") if warning else ("error", "red")
    return Text.assemble(
        *(f"{line}\n" for line in lines),
        (f"{kind}: {message.removeprefix('warning: ')}", style),
    )


def stop_block(command: str, text: str, root: Path) -> Text:
    """Return the block of an error that stops a command (spec 000382).

    Args:
        command: The command line, `spezi <arguments>`.
        text: The error.
        root: The base of a relative path.

    Returns:
        The `Command` line, the `File` lines when the error names a file and a line, and the
        red line `error: <message>`.
    """
    lines, message = file_lines(text, root)
    return Text.assemble(
        f'  Command "{command}"\n',
        *(f"{line}\n" for line in lines),
        (f"error: {message}", "red"),
    )


def _summary_mark(errors: tuple[str, ...], warnings: tuple[str, ...]) -> tuple[str, str]:
    """Return the mark and the style of the summary of the check (spec 000076).

    Args:
        errors: The errors.
        warnings: The warnings.

    Returns:
        Green without errors and warnings, yellow with only warnings, else red.
    """
    match errors, warnings:
        case (), ():
            return "✓", "bold green"
        case (), _:
            return "!", "bold yellow"
        case _:
            return "✗", "bold red"


def done(text: str) -> Text:
    """Return a message of success.

    Args:
        text: The message.

    Returns:
        The message with a green mark.
    """
    return Text.assemble(("✓ ", "bold green"), text)


def outcome(text: str, hints: tuple[str, ...]) -> Group:
    """Return the message of a command with a green mark and its hints below it.

    Each line of the message and each line of a repository gets a green mark (spec 000067,
    000083). A hint of a migration that ran gets a blue mark, as the lines of the changed
    files (spec 000081).

    Args:
        text: The message.
        hints: The hints.

    Returns:
        The message, the migrations, and the other hints.
    """
    return Group(
        *(done(line) for line in text.splitlines()),
        *(_hint(h) for h in hints),
    )


def _hint(hint: str) -> Text:
    """Return one hint: a migration with a blue mark, a repository with a green mark.

    Args:
        hint: The hint.

    Returns:
        The formatted hint.
    """
    match hint:
        case _ if hint.startswith(MIGRATED):
            return Text.assemble(("↻ ", "bold blue"), (hint.removeprefix(MIGRATED), "blue"))
        case _ if REPO_LINE.fullmatch(hint):
            return done(hint)
        case _:
            return Text(hint)


def file_list(changed: tuple[tuple[Mark, str], ...]) -> Group:
    """Return the changed files as in `git status --short`, with a color per mark (spec 000077).

    Args:
        changed: The mark and the path of each change.

    Returns:
        One line for each file.
    """
    return Group(
        *(
            Text.assemble((f"{m} ", f"bold {_MARK_STYLE[m]}"), (p, _MARK_STYLE[m]))
            for m, p in changed
        )
    )
