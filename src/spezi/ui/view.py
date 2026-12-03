"""The formatted output of the command `spezi` for a terminal (spec 000076)."""

from __future__ import annotations

import itertools
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.markdown import Markdown
from rich.measure import Measurement
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from spezi.changes import MIGRATED, REPO_LINE, Mark
from spezi.checks.check import Count, summary
from spezi.specs.project import SHOWN_PATH, Spec, Status, plain_path

_STATUS_STYLE: Mapping[Status, str] = {
    Status.APPROVED: "green",
    Status.DRAFT: "yellow",
    Status.REPLACED: "dim",
    Status.REMOVED: "dim strike",
}

_WIDE = 10_000

_MARK_STYLE: Mapping[Mark, str] = {
    Mark.ADDED: "green",
    Mark.MODIFIED: "yellow",
    Mark.DELETED: "red",
}


@dataclass(frozen=True, slots=True)
class _Whole:
    """A part of the output that keeps its full width in a narrow terminal (spec 000389).

    Attributes:
        inner: The part.
    """

    inner: RenderableType

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        """Render the part at its full width, so that the terminal breaks a long line.

        Args:
            console: The console.
            options: The options of the console.

        Returns:
            The segments of the part.
        """
        width = Measurement.get(console, options.update_width(_WIDE), self.inner).maximum
        return console.render(self.inner, options.update_width(max(options.max_width, width)))


def console() -> Console:
    """Return the console of stdout."""
    return Console(highlight=False, soft_wrap=True)


def table(specs: Iterable[Spec]) -> _Whole:
    """Return a table of rules: kind letter, short form, status and title (spec 000072).

    Args:
        specs: The rules.

    Returns:
        The table.
    """
    grid = Table(box=None, header_style="bold", pad_edge=False)
    for name, style in (("Kind", "bold cyan"), ("ID", "bold"), ("Status", ""), ("Title", "")):
        grid.add_column(name, style=style, no_wrap=True)
    for spec in specs:
        grid.add_row(
            spec.prefix,
            spec.short,
            Text(spec.status or "", style=_STATUS_STYLE[spec.status] if spec.status else ""),
            spec.title,
        )
    return _Whole(grid)


def spec_text(text: str) -> Group:
    """Return the front matter as YAML between two lines `---` and the body as Markdown.

    Args:
        text: The text of a spec file.

    Returns:
        The two parts (spec 000076).
    """
    _, head, body = text.split("---\n", 2) if text.startswith("---\n") else ("", "", text)
    line = Text("---", style="dim")
    yaml = _Whole(Syntax(head.rstrip(), "yaml", background_color="default"))
    return Group(*((line, yaml, line) if head else ()), Markdown(body))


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
    blocks = (
        *(problem(e, root, warning=False) for e in errors),
        *(problem(w, root, warning=True) for w in warnings),
    )
    return Group(
        *(Text.assemble(block, "\n") for block in blocks[:-1]),
        *blocks[-1:],
        Text(f"{mark} {summary(count, errors, warnings)}", style=style),
    )


_AT_LINE = re.compile(rf"(?P<path>{SHOWN_PATH}):(?P<line>[0-9]+): (?P<message>.*)", re.DOTALL)
"""An error or a warning with a file and a line."""

_AT_FILE = re.compile(rf"(?P<path>{SHOWN_PATH}): (?P<message>.*)", re.DOTALL)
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
        case None, re.Match() if (root / plain_path(at_file["path"])).is_file():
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


HELP_WORDS = ("add", "change", "fix", "give", "pass", "run", "set", "switch", "take", "use")
"""The first words of a part of a message that tells the person what to do (spec 000382)."""


def _part_line(part: str, margin: int) -> str:
    """Return the line of one part of a message after its first part (spec 000382).

    Args:
        part: The part.
        margin: The number of spaces before the `=`.

    Returns:
        A `help` line when the part starts with one of the words of `HELP_WORDS`, else a
        `note` line.
    """
    kind = "help" if part.split(" ", 1)[0] in HELP_WORDS else "note"
    return f"{' ' * margin}= {kind}: {part}"


def _place_lines(path: str | None, number: int | None, code: str) -> tuple[str, ...]:
    """Return the lines of the place of an error or a warning (spec 000382).

    Args:
        path: The file, or None.
        number: The line, or None.
        code: The text of the line, or empty.

    Returns:
        No line without a file, the `-->` line without a text of the line, else the `-->`
        line, the line with the number and the text, and the line of `^`.
    """
    match path, number, code:
        case None, _, _:
            return ()
        case _, None, _:
            return (f"  --> {path}",)
        case _, _, "":
            return (f"{' ' * (len(str(number)) + 1)}--> {path}:{number}",)
        case _:
            bar = f"{' ' * (len(str(number)) + 2)}|"
            return (
                f"{' ' * (len(str(number)) + 1)}--> {path}:{number}",
                bar,
                f" {number} | {code}",
                f"{bar} {'^' * len(code)}",
            )


_TOKEN = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|; |.""", re.DOTALL)
"""A quoted value, the separator of two parts, or one other character of a message."""


def parts(message: str) -> tuple[str, ...]:
    """Split a message into its parts at each `; ` outside a quoted value (spec 000382).

    Args:
        message: The message.

    Returns:
        The parts. A `; ` in a value in quotes does not split the message.
    """
    tokens = tuple(m.group(0) for m in _TOKEN.finditer(message))
    cuts = (-1, *(i for i, t in enumerate(tokens) if t == "; "), len(tokens))
    return tuple("".join(tokens[a + 1 : b]) for a, b in itertools.pairwise(cuts))


def _shorten(code: str, room: int) -> str:
    """Return a line of a file that fits in the room of the terminal (spec 000382).

    Args:
        code: The text of the line.
        room: The number of characters that fit.

    Returns:
        The line, or its start and `…` when it is longer than the room.
    """
    return code if len(code) <= room else code[: max(room - 1, 1)] + "…"


def problem(text: str, root: Path, *, warning: bool) -> Text:
    """Return the block of an error or a warning, with the message first (spec 000382).

    Args:
        text: The error or the warning.
        root: The base of a relative path.
        warning: True for a warning.

    Returns:
        The block. The first line is red for an error and yellow for a warning. A line of a file
        that is wider than the terminal ends with `…`.
    """
    path, number, message = _place(text, root)
    line = "" if path is None or number is None else _line_text(root / plain_path(path), number)
    code = _shorten(line, console().width - len(str(number)) - 4) if line else ""
    first, *rest = parts(message.removeprefix("warning: "))
    kind, style = ("warning", "yellow") if warning else ("error", "red")
    margin = len(str(number)) + 2 if code else 2
    lines = (*_place_lines(path, number, code), *(_part_line(p, margin) for p in rest))
    return Text.assemble((f"{kind}: {first}", style), *(f"\n{line}" for line in lines))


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
