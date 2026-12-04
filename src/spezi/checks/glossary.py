"""Check the term specs and the glossary specs.

The rules: spec 000409, 000410, 000411, 000412, 000413, 000414, 000415, 000416, 000417, 000418.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import cast

from spezi.checks.context import Context, Errors, error_if, where
from spezi.checks.sections import FENCE, MERMAID_BLOCK, MERMAID_STYLE, by_heading, headings
from spezi.specs.project import IN_FORCE, Project, Spec

_TERM_SECTIONS = ("## Synonyms", "## Example")
_GLOSSARY_SECTIONS = ("## Diagram", "## Terms")
_TERMS_HEAD = "| Term | Spec |"
_NONE = "None"
_SYNONYM = re.compile(r"^-[ \t]+`([^`]+)`[ \t]*$")
_SPEC_CELL = re.compile(r"^\(spec ([0-9]{6})\)$")
_SHAPE = re.compile(
    r"([A-Za-z0-9_]+)[ \t]*"
    r"(?:\[\[|\[\(|\(\[|\(\(|\{\{|\[|\(|\{|>)"
    r"[ \t]*(\"?)(.+?)\2[ \t]*"
    r"(?:\]\]|\)\]|\]\)|\)\)|\}\}|\]|\)|\})"
)
_LINK = re.compile(
    r"[ \t]*(?:"
    r"--[ \t]+(?P<dash>[^|]+?)[ \t]+(?:-->|---)"
    r"|==[ \t]+(?P<thick>[^|]+?)[ \t]+(?:==>|===)"
    r"|-\.[ \t]+(?P<dot>[^|]+?)[ \t]+\.->"
    r"|(?:<?-->|<?==>|<?-\.->|---|===|-\.-)(?:\|(?P<pipe>[^|]*)\|)?"
    r")[ \t]*"
)
_LINK_SPLIT = re.compile(re.sub(r"\(\?P<[a-z]+>", "(?:", _LINK.pattern))
_SKIP = re.compile(r"^(?:flowchart|graph|subgraph|end|direction)\b")


@dataclass(frozen=True, slots=True)
class _Diagram:
    """The nodes and the arrows of a glossary flowchart.

    Attributes:
        labels: The label of each node, by the ID of the node.
        unlabeled: The lines with an arrow without a label.
    """

    labels: Mapping[str, str]
    unlabeled: tuple[str, ...]


def _without_fences(text: str) -> str:
    """Return a Markdown text with each fenced code block as empty lines.

    Args:
        text: The Markdown text.

    Returns:
        The text with the same count of lines.
    """
    lines = text.split("\n")
    fences = tuple(i for i, line in enumerate(lines) if line.startswith("```"))
    return "\n".join(
        "" if line.startswith("```") or sum(1 for f in fences if f < i) % 2 else line
        for i, line in enumerate(lines)
    )


def synonyms(spec: Spec) -> tuple[str, ...] | None:
    """Return the words of `## Synonyms` of a term spec (spec 000411).

    Args:
        spec: The term spec.

    Returns:
        The words, an empty tuple for `- None`, or None when the list is not valid.
    """
    items = tuple(
        line.strip()
        for line in by_heading(spec.body).get("## Synonyms", "").splitlines()
        if line.strip()
    )
    found = tuple(_SYNONYM.match(item) for item in items)
    match items:
        case (only,) if only == f"- {_NONE}":
            return ()
        case ():
            return None
        case _:
            return (
                None
                if any(m is None for m in found)
                else tuple(m.group(1) for m in found if m is not None)
            )


def _terms_rows(spec: Spec) -> tuple[tuple[str, str], ...] | None:
    """Return the term and the spec cell of each row of `## Terms` (spec 000417).

    Args:
        spec: The glossary spec.

    Returns:
        The rows, or None without a valid table.
    """
    section = by_heading(spec.body).get("## Terms", "")
    lines = tuple(ln.strip() for ln in section.splitlines() if ln.strip().startswith("|"))
    cells = tuple(tuple(c.strip() for c in ln.strip("|").split("|")) for ln in lines[2:])
    valid = (
        len(lines) >= 3
        and re.sub(r"\s+", " ", lines[0]) == _TERMS_HEAD
        and all(len(c) == 2 for c in cells)
    )
    return tuple((c[0], c[1]) for c in cells) if valid else None


def listed_numbers(specs: Iterable[Spec]) -> frozenset[str]:
    """Return the numbers that the `## Terms` tables of the glossary specs in force name.

    Args:
        specs: The rules of the project.

    Returns:
        The numbers.
    """
    return frozenset(
        found.group(1)
        for s in specs
        if s.prefix == "G" and s.status in IN_FORCE
        for _, cell in _terms_rows(s) or ()
        if (found := _SPEC_CELL.match(cell)) is not None
    )


def _label(link: re.Match[str]) -> str:
    """Return the label of one arrow of a flowchart.

    Args:
        link: The match of the arrow.

    Returns:
        The label, or an empty text.
    """
    return next((v.strip() for v in link.groupdict().values() if v and v.strip()), "")


def _diagram(text: str) -> _Diagram:
    """Read the nodes and the arrows of a flowchart.

    Args:
        text: The text of the Mermaid block.

    Returns:
        The nodes and the arrows without a label.
    """
    lines = tuple(
        ln.strip()
        for ln in re.sub(r"%%.*$", "", text, flags=re.MULTILINE).splitlines()
        if ln.strip() and not _SKIP.match(ln.strip())
    )
    shapes = tuple(m for ln in lines for m in _SHAPE.finditer(ln))
    named = {m.group(1): m.group(3).strip() for m in shapes}
    plain = tuple(_SHAPE.sub(lambda m: m.group(1), ln) for ln in lines)
    links = tuple((ln, tuple(_LINK.finditer(ln))) for ln in plain)
    ids = (
        node.strip()
        for ln, _ in links
        for part in _LINK_SPLIT.split(ln)
        if part
        for node in part.split("&")
        if re.fullmatch(r"[ \t]*[A-Za-z0-9_]+[ \t]*", node)
    )
    unlabeled = tuple(ln for ln, found in links if any(not _label(m) for m in found))
    return _Diagram({node: named.get(node, node) for node in ids}, unlabeled)


def check_term(ctx: Context, spec: Spec) -> Errors:
    """Check the sections and the list of synonyms of a term spec (spec 000409, 000411).

    Args:
        ctx: The context of the check.
        spec: The term spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    if headings(spec) != (f"# {spec.title}", *_TERM_SECTIONS):
        return (
            f"{rel}: the body must have the # title, then {', '.join(_TERM_SECTIONS)} (000409)",
        )
    return error_if(
        synonyms(spec) is None,
        f"{rel}: ## Synonyms must hold a list with one word in backticks in each item,"
        f" or the one item - {_NONE} (000411)",
    )


def _row_errors(ctx: Context, rel: str, rows: tuple[tuple[str, str], ...]) -> Errors:
    """Check that each row of `## Terms` names a term spec with its title (spec 000417).

    Args:
        ctx: The context of the check.
        rel: The path of the glossary spec.
        rows: The rows of `## Terms`.

    Returns:
        The errors.
    """
    return tuple(
        error
        for term, cell in rows
        for error in _cell_error(ctx, rel, term, cell, _SPEC_CELL.match(cell))
    )


def _cell_error(
    ctx: Context, rel: str, term: str, cell: str, found: re.Match[str] | None
) -> Errors:
    """Check the column `Spec` of one row of `## Terms`.

    Args:
        ctx: The context of the check.
        rel: The path of the glossary spec.
        term: The text of the column `Term`.
        cell: The text of the column `Spec`.
        found: The match of `(spec <number>)` in the cell, or None.

    Returns:
        The errors.
    """
    match found:
        case None:
            return (f"{rel}: row {term!r} must name its term spec as (spec <number>) (000417)",)
        case _:
            return _row_error(rel, term, cell, ctx.local.get(found.group(1)))


def _row_error(rel: str, term: str, cell: str, target: Spec | None) -> Errors:
    """Check one row of `## Terms` against the spec that it names.

    Args:
        rel: The path of the glossary spec.
        term: The text of the column `Term`.
        cell: The text of the column `Spec`.
        target: The spec that the row names, or None.

    Returns:
        The errors.
    """
    match target:
        case None:
            return (f"{rel}: row {term!r}: {cell} is no spec of the project (000417)",)
        case Spec(prefix=prefix) if prefix != "T":
            return (f"{rel}: row {term!r}: {cell} is no term spec (000417)",)
        case Spec(title=title) if title != term:
            return (f"{rel}: row {term!r} must have the title of {cell}: {title!r} (000417)",)
        case _:
            return ()


def _diagram_errors(
    ctx: Context, rel: str, diagram: str, rows: tuple[tuple[str, str], ...]
) -> Errors:
    """Check the flowchart of a glossary spec against its table.

    The rules: spec 000037, 000188, 000415, 000416, 000418.

    Args:
        ctx: The context of the check.
        rel: The path of the glossary spec.
        diagram: The text of the Mermaid block.
        rows: The rows of `## Terms`.

    Returns:
        The errors.
    """
    lines = tuple(
        ln.strip() for ln in diagram.splitlines() if ln.strip() and not ln.strip().startswith("%%")
    )
    read = _diagram(diagram)
    nodes = frozenset(read.labels.values())
    terms = tuple(term for term, _ in rows)
    limit = ctx.project.config.max_elements
    return (
        *error_if(
            not lines or lines[0].split()[0] != "flowchart",
            f"{rel}: the glossary diagram must start with flowchart (000415)",
        ),
        *error_if(
            bool(MERMAID_STYLE.search(diagram)),
            f"{rel}: the diagram must not hold styles, colors or click actions (000188)",
        ),
        *(f"{rel}: the arrow in {line!r} has no label (000416)" for line in read.unlabeled),
        *error_if(
            len(rows) > limit, f"{rel}: {len(rows)} terms; a diagram has at most {limit} (000037)"
        ),
        *(
            f"{rel}: node {label!r} of the diagram has no row in ## Terms (000418)"
            for label in sorted(nodes - frozenset(terms))
        ),
        *(
            f"{rel}: term {term!r} of ## Terms has no node in the diagram (000418)"
            for term in terms
            if term not in nodes
        ),
    )


def check_glossary(ctx: Context, spec: Spec) -> Errors:
    """Check the sections, the flowchart and the table of a glossary spec.

    The rules: spec 000414, 000415, 000417.

    Args:
        ctx: The context of the check.
        spec: The glossary spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    if headings(spec) != (f"# {spec.title}", *_GLOSSARY_SECTIONS):
        return (
            f"{rel}: the body must have the # title, then {', '.join(_GLOSSARY_SECTIONS)} (000414)",
        )
    section = by_heading(spec.body)["## Diagram"]
    blocks = cast("list[str]", MERMAID_BLOCK.findall(section))
    rows = _terms_rows(spec)
    single = len(FENCE.findall(section)) == 2
    match (blocks, rows):
        case ([str() as diagram], tuple() as found) if single:
            return (*_row_errors(ctx, rel, found), *_diagram_errors(ctx, rel, diagram, found))
        case ([_], None) if single:
            return (f"{rel}: ## Terms must hold the table {_TERMS_HEAD} (000417)",)
        case _:
            return (f"{rel}: ## Diagram must hold exactly one mermaid code block (000415)",)


def term_errors(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return an error for each term spec in force that no glossary spec in force lists (000412).

    Args:
        project: The project.
        specs: The rules of the project.

    Returns:
        The errors.
    """
    listed = listed_numbers(specs)
    return tuple(
        f"{where(project, s)}: the term {s.title!r} is in no glossary spec (000412)"
        for s in specs
        if s.prefix == "T" and s.status in IN_FORCE and s.number not in listed
    )


def synonym_findings(
    project: Project, specs: tuple[Spec, ...], body_line: Callable[[Spec], int]
) -> Errors:
    """Return a warning for each synonym of a term spec in a different spec (spec 000413).

    Args:
        project: The project.
        specs: The rules of the project.
        body_line: The count of lines before the body of a spec.

    Returns:
        The warning lines.
    """
    words = tuple(
        (term, word, re.compile(rf"(?<![\w-]){re.escape(word)}(?![\w-])", re.IGNORECASE))
        for term in specs
        if term.prefix == "T"
        for word in synonyms(term) or ()
    )
    return tuple(
        f"{where(project, s)}:{body_line(s) + n}: warning: {word!r} is a synonym of the"
        f" term {term.title!r} (000413)"
        for s in specs
        if s.prefix != "G"
        for n, line in enumerate(_without_fences(s.body).split("\n"), start=1)
        for term, word, pattern in words
        if term.number != s.number and pattern.search(line)
    )
