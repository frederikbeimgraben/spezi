"""Migration 7: write each reference to a rule as `(spec <ref>)` (spec 000017).

The old kit wrote a reference in the code with a section sign before the short form, and a
reference in a Markdown file as the bare rule number. The migration writes each of them as
`(spec <ref>)`. A list of references in one pair of parentheses becomes one list, and a range
`<a> to <b>` becomes the list of each number from `a` to `b`. In a Markdown file, the migration
does not change the front matter, a code block, text in backticks or a table that `spezi`
writes. In a rule, it does not change the `#` heading, which repeats the title. A bare number
without a repository or a kind path changes only when it is the number of a rule of the project
or of a copy, so that other numbers stay (spec 000278). The skills of
the kit in a project get the foreign short form of the rules of the kit.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection
from functools import reduce
from pathlib import Path

from spezi.changes import write_text
from spezi.specs.project import CONFIG_NAME, KIT_REPO, NUMBER, PREFIXES, REPO, hidden, read_config
from spezi.specs.refs import SPEC_REF, for_project, markdown_files, prose, references

COMMIT = "6bbce6f83d3451c3d3b34ecb35296eb43aeaea1a"
DESCRIPTION = "write each reference to a rule as (spec <ref>)"

RULE = rf"(?:{REPO}:)?(?:(?:{PREFIXES})/[a-z0-9/-]+/)?{NUMBER}"
_OLD = rf"§ ?{RULE}(?![0-9])"
_BARE = rf"(?<![\w/.:§-]){RULE}(?![\w-])"
_JOIN = r"(?:, | to )"
_OLD_GROUP = re.compile(rf"\(({_OLD}(?:{_JOIN}{_OLD})*)\)")
_OLD_SINGLE = re.compile(rf"§ ?({RULE})(?![0-9])")
_BARE_GROUP = re.compile(rf"\(({_BARE}(?:{_JOIN}{_BARE})*)\)")
_BARE_SINGLE = re.compile(rf"({_BARE})")
type Change = Callable[[re.Match[str]], str]

_RANGE = re.compile(rf"({RULE}) to ({RULE})")
_PLAIN = re.compile(rf"{NUMBER}")
_FILE_NUMBER = re.compile(rf"^({NUMBER})_")
HEADING = re.compile(r"^# .*$", re.MULTILINE)


def _expand(match: re.Match[str]) -> str:
    """Return the list of each number of a range.

    Args:
        match: A range `<a> to <b>`.

    Returns:
        The numbers from `a` to `b`, with `, ` between them, with the repository of `a`.
    """
    first, last = match[1], match[2]
    repo, _, number = first.rpartition(":")
    return ", ".join(
        f"{repo}:{n:06d}" if repo else f"{n:06d}"
        for n in range(int(number[-6:]), int(last[-6:]) + 1)
    )


def _list(inner: str) -> str:
    """Return the items of an old list as the text of a `(spec ...)` reference.

    Args:
        inner: The text between the parentheses.

    Returns:
        The reference.
    """
    return f"(spec {_RANGE.sub(_expand, inner.replace('§ ', '').replace('§', ''))})"


def code_references(text: str) -> str:
    """Write each old reference of a code file as `(spec <ref>)`.

    Args:
        text: The text of the file.

    Returns:
        The new text.
    """
    return _OLD_SINGLE.sub(lambda m: f"(spec {m[1]})", _OLD_GROUP.sub(lambda m: _list(m[1]), text))


def _rule(rel: str) -> bool:
    """Return True for a rule, whose `#` heading repeats the title.

    Args:
        rel: The path below the root of the project, or empty for a rule of a copy.

    Returns:
        True for a Markdown file below `specs/` that is not the index.
    """
    return rel == "" or (rel.startswith("specs/") and rel != "specs/README.md")


def _known(refs: str, known: frozenset[str]) -> bool:
    """Return True when each bare number of a reference or a list names a known rule.

    Args:
        refs: A reference, or the text between the parentheses of a list.
        known: The numbers of the rules of the project and of its copies.

    Returns:
        True when each item with no repository and no kind path is in `known`.
    """
    return all(
        item.strip() in known for item in re.split(_JOIN, refs) if _PLAIN.fullmatch(item.strip())
    )


def _numbers(folder: Path) -> frozenset[str]:
    """Return the number of each rule file below a folder.

    Args:
        folder: The folder.

    Returns:
        The numbers of the file names `<number>_<name>.md`.
    """
    return frozenset(
        m[1] for p in folder.rglob("*.md") if p.is_file() and (m := _FILE_NUMBER.match(p.name))
    )


def _step(text: str, rel: str, pattern: re.Pattern[str], change: Change) -> str:
    """Change each match of a pattern that lies in the prose and in no reference.

    Args:
        text: The text of the file.
        rel: The path of the file below the root of the project.
        pattern: The old form.
        change: The new text of a match.

    Returns:
        The new text.
    """
    plain = prose(text, rel)
    mask = HEADING.sub(lambda m: " " * len(m[0]), plain) if _rule(rel) else plain
    spans = tuple((m.start(), m.end()) for m in SPEC_REF.finditer(text))
    return pattern.sub(
        lambda m: (
            change(m)
            if mask[m.start() : m.end()] == m[0] and not any(s <= m.start() < e for s, e in spans)
            else m[0]
        ),
        text,
    )


def _singles(text: str, rel: str, known: frozenset[str]) -> str:
    """Write each bare number of a known rule as `(spec <ref>)`.

    A number in a list that names a rule that is not known stays, because the list stays.

    Args:
        text: The text of the file.
        rel: The path of the file below the root of the project.
        known: The numbers of the rules of the project and of its copies.

    Returns:
        The new text.
    """
    kept = tuple(
        (m.start(), m.end()) for m in _BARE_GROUP.finditer(text) if not _known(m[1], known)
    )
    return _step(
        text, rel, _BARE_SINGLE, lambda m: f"(spec {m[1]})" if _free(m, known, kept) else m[0]
    )


def _free(match: re.Match[str], known: frozenset[str], kept: tuple[tuple[int, int], ...]) -> bool:
    """Tell if a bare number names a known rule and is not in a list that stays.

    Args:
        match: The bare number.
        known: The numbers of the rules of the project and of its copies.
        kept: The start and the end of each list that stays.

    Returns:
        True when the number becomes `(spec <ref>)`.
    """
    return _known(match[1], known) and not any(s <= match.start() < e for s, e in kept)


def markdown_references(text: str, rel: str, known: frozenset[str]) -> str:
    """Write each old reference of a Markdown file as `(spec <ref>)`.

    Args:
        text: The text of the file.
        rel: The path of the file below the root of the project.
        known: The numbers of the rules of the project and of its copies.

    Returns:
        The new text.
    """
    steps: tuple[tuple[re.Pattern[str], Change], ...] = (
        (_OLD_GROUP, lambda m: _list(m[1])),
        (_OLD_SINGLE, lambda m: f"(spec {m[1]})"),
        (_BARE_GROUP, lambda m: _list(m[1]) if _known(m[1], known) else m[0]),
    )
    return _singles(reduce(lambda done, step: _step(done, rel, *step), steps, text), rel, known)


def converted(text: str) -> bool:
    """Return True when a skill already names a rule of the kit in a `(spec ...)` reference.

    A skill before this migration names the rules with `§`, so only a skill in the form for the
    project holds such a reference.

    Args:
        text: The text of the skill before the migration.

    Returns:
        True for a skill in the form for the project.
    """
    return any(r.startswith(f"{KIT_REPO}:") for r in references(text))


def skill_references(upstream: Collection[str], text: str, *, done: bool) -> str:
    """Give a skill of the kit the foreign short form of the rules of the kit, one time.

    A skill in the form for the project stays. Its local short forms name the project specs that
    replace a rule of the kit (spec 000355, 000278).

    Args:
        upstream: The repositories of `[upstream]` in `spezi.toml` of the project.
        text: The text of the skill.
        done: True when the skill was in the form for the project before the migration.

    Returns:
        The new text.
    """
    return text if done else for_project(upstream, text)


def _rewrite(path: Path, change: Callable[[str], str]) -> None:
    """Change a text file when the change gives a different text.

    Args:
        path: The file.
        change: The change of the text.
    """
    text = path.read_text(encoding="utf-8")
    new = change(text)
    if new != text:
        write_text(path, new)


def project(root: Path) -> None:
    """Write the references in the code and in the Markdown files of the project.

    Args:
        root: The root of the project.
    """
    config = read_config(root / CONFIG_NAME)
    code = (
        p
        for folder in config.code_dirs
        for p in sorted((root / folder).rglob("*"))
        if p.is_file() and p.suffix in config.code_suffixes and "node_modules" not in p.parts
    )
    specs = root / "specs"
    rules = (
        p.relative_to(root).as_posix()
        for p in sorted(specs.rglob("*.md"))
        if p.is_file() and not hidden(p.relative_to(specs))
    )
    others = (
        rel
        for rel in markdown_files(root, new=True)
        if not rel.startswith("specs/") or not hidden(Path(rel).relative_to("specs"))
    )
    texts = tuple(dict.fromkeys((*rules, *others)))
    skills = tuple(sorted((root / ".claude" / "skills").glob("spezi-*/**/*.md")))
    done = frozenset(p for p in skills if converted(p.read_text(encoding="utf-8")))
    for path in code:
        _rewrite(path, code_references)
    known = _numbers(specs)
    for rel in texts:
        _rewrite(root / rel, lambda text, rel=rel: markdown_references(text, rel, known))
    for path in skills:
        _rewrite(
            path,
            lambda text, path=path: skill_references(config.upstream, text, done=path in done),
        )


def copy(folder: Path) -> None:
    """Write the references in the rules of a copy.

    Args:
        folder: The folder of the copy.
    """
    known = _numbers(folder)
    for path in sorted(p for p in folder.rglob("*.md") if p.is_file()):
        rel = "specs/README.md" if path == folder / "README.md" else ""
        _rewrite(path, lambda text, rel=rel: markdown_references(text, rel, known))
