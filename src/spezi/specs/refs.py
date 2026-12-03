"""References to rules in a text: `(spec <ref>)` (spec 000017).

A reference holds a list of short forms, with `, ` between two items. In a Markdown file, a
rule number must not stand outside a reference, except in the front matter, in the tables that
`spezi` writes, and in backticks or in a code block.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from spezi.specs.project import AT_REF, IN_FORCE, KIT_REPO, LONG_LOCAL, NUMBER, PREFIXES, REPO, Spec

SPEC_REF = re.compile(r"\(spec ([^()\n]*)\)")
ITEM = re.compile(rf"(?:{AT_REF}|{REPO}:)?{NUMBER}")
LOOSE_ITEM = re.compile(rf"(?:{AT_REF}(?={NUMBER})|{REPO}:)?(?:{LONG_LOCAL}|{NUMBER})")
_OLD_REF = re.compile(rf"§ ?((?:{REPO}:)?(?:(?:{PREFIXES})/[a-z0-9/-]+/)?{NUMBER})(?![0-9])")
_BARE_REF = re.compile(rf"(?<![\w/.:§@-])((?:{AT_REF}|{REPO}:)?{NUMBER})(?![\w-])")
_FRONT_MATTER = re.compile(r"\A---\n.*?^---$", re.MULTILINE | re.DOTALL)
FENCE = re.compile(r"^ *(```|~~~)[^\n]*\n.*?^ *\1[^\n]*$", re.MULTILINE | re.DOTALL)
INLINE_CODE = re.compile(r"`[^`\n]*`")
_TABLE_ROW = re.compile(r"^\|.*$", re.MULTILINE)
BLOCK = re.compile(
    r"^<!-- (?:spezi|specs):begin .*?^<!-- (?:spezi|specs):end -->$", re.MULTILINE | re.DOTALL
)


@dataclass(frozen=True, slots=True)
class _Item:
    """One item of a `(spec ...)` reference.

    Attributes:
        text: The text of the item.
        start: The offset of the first character in the text.
        end: The offset after the last character in the text.
    """

    text: str
    start: int
    end: int


def _blank(text: str, pattern: re.Pattern[str]) -> str:
    """Replace each match with spaces, but keep the line breaks.

    Args:
        text: The text.
        pattern: The parts to remove.

    Returns:
        The text with the same length and the same lines.
    """
    return pattern.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)


def prose(text: str, rel: str = "") -> str:
    """Return the text of a Markdown file without the parts that the rule does not cover.

    Args:
        text: The text of the file.
        rel: The path of the file below the root of the project.

    Returns:
        The text with spaces in place of the front matter, the code blocks, the text in
        backticks and the tables that `spezi` writes.
    """
    plain = _blank(_blank(_blank(text, _FRONT_MATTER), FENCE), INLINE_CODE)
    match rel:
        case "specs/README.md":
            return _blank(plain, _TABLE_ROW)
        case "AGENTS.md":
            return _blank(plain, BLOCK)
        case _:
            return plain


def items(text: str) -> Iterator[_Item]:
    """Return the items of each `(spec ...)` reference in a text.

    Args:
        text: The text.

    Returns:
        The items, in the order of the text.
    """
    return (
        _Item(part, start, start + len(part))
        for m in SPEC_REF.finditer(text)
        for part, start in _parts(m[1], m.start(1))
    )


def _parts(inner: str, offset: int) -> Iterator[tuple[str, int]]:
    """Return each part of a list with its offset.

    Args:
        inner: The text between `(spec ` and `)`.
        offset: The offset of the text.

    Returns:
        The parts and their offsets.
    """
    starts = (0, *(m.end() for m in re.finditer(", ", inner)))
    ends = (*(m.start() for m in re.finditer(", ", inner)), len(inner))
    return ((inner[s:e], offset + s) for s, e in zip(starts, ends, strict=True))


def bad_references(text: str) -> Iterator[str]:
    """Return each `(spec ...)` reference with a rule number and more than short forms.

    A reference without a rule number, for example `(spec <number>)`, is a placeholder.

    Args:
        text: The text.

    Returns:
        The whole references.
    """
    return (
        m[0]
        for m in SPEC_REF.finditer(text)
        if re.search(r"[0-9]{6}", m[1])
        and not all(ITEM.fullmatch(part) for part, _ in _parts(m[1], 0))
    )


def references(text: str) -> Iterator[str]:
    """Return the short form of each item that is a short form.

    Args:
        text: The text.

    Returns:
        The short forms.
    """
    return (i.text for i in items(text) if ITEM.fullmatch(i.text))


def old_references(text: str) -> Iterator[str]:
    """Return each rule ID after a `§`.

    Args:
        text: The text.

    Returns:
        The rule IDs.
    """
    return (m[1] for m in _OLD_REF.finditer(text))


def bare_numbers(text: str) -> Iterator[str]:
    """Return each rule number outside a `(spec ...)` reference.

    Args:
        text: The prose of a Markdown file (see `prose`).

    Returns:
        The rule numbers and the foreign short forms.
    """
    return (m[1] for m in _BARE_REF.finditer(_blank(text, SPEC_REF)))


def kit_form(text: str) -> str:
    """Give each local item of each `(spec ...)` reference the repository of the kit.

    A text of the kit names the rules of the kit with the local short form. In a project, these
    rules are rules of a copy, so the text needs the foreign short form (spec 000047).

    Args:
        text: A text of the kit.

    Returns:
        The text for a project.
    """
    return SPEC_REF.sub(lambda m: f"(spec {', '.join(map(_foreign, _parts(m[1], 0)))})", text)


def _foreign(part: tuple[str, int]) -> str:
    """Return one item of a reference of the kit in the foreign short form.

    Args:
        part: The item and its place.

    Returns:
        The item with the name of the kit, or the same item when it names a different repository.
    """
    item = part[0]
    match item:
        case _ if not ITEM.fullmatch(item):
            return item
        case _ if item.startswith("@"):
            return f"{KIT_REPO}{item}"
        case _ if ":" in item:
            return item
        case _:
            return f"{KIT_REPO}:{item}"


def for_project(upstream: Collection[str], text: str) -> str:
    """Return a text of the kit for a project.

    Args:
        upstream: The repositories of `[upstream]` in `spezi.toml` of the project.
        text: A text of the kit.

    Returns:
        The text with the foreign short form when the project takes the kit as an upstream, else
        the text as it is, for the kit itself.
    """
    return kit_form(text) if KIT_REPO in upstream else text


def replacements(specs: Iterable[Spec]) -> Mapping[str, tuple[str, ...]]:
    """Return the project specs that replace each rule of a copy (spec 000355).

    Args:
        specs: The specs of the project.

    Returns:
        The numbers of the specs in force that name the rule in `replaces`, sorted, by the
        short form of the rule.
    """
    pairs = tuple(
        (entry, s.number)
        for s in specs
        if s.status in IN_FORCE
        for entry in s.entries("replaces") or ()
        if ":" in entry
    )
    return {
        rule: tuple(sorted({n for r, n in pairs if r == rule})) for rule in {r for r, _ in pairs}
    }


def resolve_replaced(text: str, replaced: Mapping[str, tuple[str, ...]]) -> str:
    """Name the project specs in place of each rule of a copy that they replace (spec 000355).

    A reference with such a rule gets its items sorted, without a number two times.

    Args:
        text: A text, for example a skill.
        replaced: The project specs that replace each rule, from `replacements`.

    Returns:
        The text with the changed references.
    """
    return SPEC_REF.sub(lambda m: _replaced_items(m, replaced), text)


def _replaced_items(match: re.Match[str], replaced: Mapping[str, tuple[str, ...]]) -> str:
    """Return one reference with the project specs in place of the replaced rules.

    Args:
        match: The reference.
        replaced: The project specs that replace each rule.

    Returns:
        The new reference, or the same reference without a replaced rule.
    """
    items = tuple(part for part, _ in _parts(match[1], 0))
    named = sorted({n for part in items for n in replaced.get(part, (part,))})
    return f"(spec {', '.join(named)})" if any(p in replaced for p in items) else match[0]


NO_GIT = "git not found; checked all Markdown files"
"""The note of `spezi check` when git is not in `PATH` (spec 000385)."""


def _all_markdown(root: Path) -> tuple[str, ...]:
    """Return each Markdown file below the root that is not in a hidden folder (spec 000385).

    Args:
        root: The root of the project.

    Returns:
        The paths below the root, sorted.
    """
    return tuple(
        sorted(
            rel.as_posix()
            for path in root.rglob("*.md")
            for rel in (path.relative_to(root),)
            if path.is_file() and not any(part.startswith(".") for part in rel.parts[:-1])
        )
    )


def markdown_files(root: Path, *, new: bool = False) -> tuple[str, ...]:
    """Return the Markdown files that git tracks in a project.

    Args:
        root: The root of the project.
        new: True to add the new files that git does not ignore.

    Returns:
        The paths below the root, nothing outside a git repository, or each Markdown file that
        is not in a hidden folder when git is not in `PATH` (spec 000385).
    """
    try:
        listed = subprocess.run(
            [
                "git",
                "ls-files",
                "-z",
                *(("--others", "--cached", "--exclude-standard") if new else ()),
                "--",
                "*.md",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except FileNotFoundError:
        return _all_markdown(root)
    except (OSError, subprocess.CalledProcessError):
        return ()
    return tuple(p for p in listed.split("\0") if p and (root / p).is_file())
