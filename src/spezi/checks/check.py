"""Check the specs of a project and write its index.

The check covers the spec conventions: the file name, the place in the tree, the front matter,
the headings, the labels, `must` in the rule text, the paths, `replaces`, unique numbers, the
index and every reference to a rule in the code and in the Markdown files. For a protocol spec
it also checks the sections, the schema file and the examples. For a structure spec it checks
the Mermaid block and the element table. For a decision spec it checks the sections.
"""

from __future__ import annotations

import datetime
import re
import subprocess
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from functools import partial
from itertools import accumulate
from pathlib import Path, PurePosixPath

from spezi.changes import write_text
from spezi.checks.agents import AGENTS, block, marker_error, merge
from spezi.checks.breaks import breaks
from spezi.checks.context import Context, Errors, error_if, where
from spezi.checks.glossary import check_glossary, check_term, synonym_findings, term_errors
from spezi.checks.index import index
from spezi.checks.sections import DIAGRAMS, SECTION_CHECKS, check_plain, schema_path
from spezi.checks.ste import findings
from spezi.setup.lock import LOCK_NAME, Locked, lock_error, read_lock, tree_hash
from spezi.setup.transitive import Wanted, conflicts, kept, missing, wanted
from spezi.specs.cite import cite, kit_numbers
from spezi.specs.history import commit, status_at
from spezi.specs.project import (
    ATTRIBUTES_NAME,
    FILE_NAME,
    IN_FORCE,
    KINDS_BY_PREFIX,
    LONG_LOCAL,
    NUMBER,
    REPO,
    SHORT,
    UPSTREAM_ATTRIBUTE,
    Project,
    Spec,
    Status,
    hidden,
    plain_path,
    source,
    split_path,
    without_ref,
)
from spezi.specs.refs import (
    ITEM,
    bad_references,
    bare_numbers,
    items,
    markdown_files,
    old_references,
    prose,
    references,
)

_KEYS = (
    "id",
    "title",
    "kind",
    "status",
    "owner",
    "updated",
    "replaced_by",
    "replaces",
    "version",
    "media_type",
    "diagram",
    "tests",
    "protocols",
    "structures",
    "implementation",
    "scope",
)
_REQUIRED = frozenset({"id", "title", "kind", "status", "owner", "updated", "scope"})
VERSION = re.compile(r"^[1-9][0-9]*$")
_MEDIA_TYPE = re.compile(r"^[a-z]+/[a-z0-9.+-]+$")
_TEST_ENTRY = re.compile(r"^[^:\s]+:[A-Za-z_][A-Za-z0-9_.]*$")
_SKILLS = ".claude/skills/spezi-"
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_LABEL = re.compile(r"^(Reason|Test):", re.MULTILINE)
_MUST = re.compile(r"\bmust\b")
FOREIGN_REF = re.compile(rf"(?<![\w/.-])({REPO}):({NUMBER})\b")
_FOREIGN_LONG_REF = re.compile(rf"(?<![\w/.-])({REPO}):({LONG_LOCAL})\b")
_QUOTED = re.compile(r"'([^'\n]+)'")
_NO_RULE = re.compile(r"^(\S+) names (?:no rule|a rule with)")
_LIST = re.compile(r": \[[^\]]*\]")
_NAMED_REF = re.compile(rf"§[^\s]+|\(spec [^()\n]*\)|(?<![\w/.-])(?:{REPO}):[A-Za-z0-9/-]+")
_SECTION_CHECKS: Mapping[str, Callable[[Context, Spec], Errors]] = {
    **SECTION_CHECKS,
    "G": check_glossary,
    "T": check_term,
}


def _inside(path: str) -> bool:
    """Return True for a path from the repository root that stays in the repository (spec 000114).

    Args:
        path: The path of the front matter.

    Returns:
        False for an empty path, an absolute path or a path that leaves the root with `..`.
    """
    parts = PurePosixPath(path).parts
    depth = tuple(accumulate(-1 if p == ".." else 0 if p == "." else 1 for p in parts))
    return bool(path) and not PurePosixPath(path).is_absolute() and min(depth, default=0) >= 0


def _has_function(path: Path, function: str) -> bool:
    """Return True when a test file has a function (spec 000400).

    Args:
        path: The test file.
        function: The function of the entry.

    Returns:
        True for a `def` of the name in a Python file, or for the name as a full word in each
        other file. The name is the part after the last `.`.
    """
    name = re.escape(function.rsplit(".", 1)[-1])
    pattern = (
        rf"^[ \t]*(?:async[ \t]+)?def[ \t]+{name}\("
        if path.suffix == ".py"
        else rf"(?<![A-Za-z0-9_]){name}(?![A-Za-z0-9_])"
    )
    return bool(
        re.search(pattern, path.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
    )


def _test_file(root: Path, entry: str) -> bool:
    """Return True when an entry of `tests` names a test file of the project (spec 000009).

    Args:
        root: The root of the project.
        entry: The entry, `<path>:<function>`.

    Returns:
        False for a bad form, a path outside the project or a missing file.
    """
    path = entry.split(":")[0]
    return bool(_TEST_ENTRY.match(entry)) and _inside(path) and (root / path).is_file()


def _real_date(text: str) -> bool:
    """Return True for a date of the calendar in the form YYYY-MM-DD (spec 000009).

    Args:
        text: The value.

    Returns:
        True for a real date, False for an other form or a day that does not exist.
    """
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return bool(_DATE.match(text))


def _paths(ctx: Context, spec: Spec, key: str) -> Errors:
    """Return an error for each path of a list key that does not exist.

    Args:
        ctx: The context of the check.
        spec: The spec.
        key: The key of the front matter.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    return tuple(
        f"{rel}: {key} path {p!r} is not a path in the repository (000114)"
        if not _inside(p)
        else f"{rel}: {key} path {p!r} does not exist (000009)"
        for p in spec.entries(key) or ()
        if not _inside(p) or not (ctx.project.root / p).exists()
    )


def _check_implementation(ctx: Context, spec: Spec) -> Errors:
    """Check `implementation` against the status.

    Args:
        ctx: The context of the check.
        spec: The spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    value = spec.meta.get("implementation")
    match spec.status in IN_FORCE, value:
        case True, "null":
            return ()
        case True, tuple() if value:
            return _paths(ctx, spec, "implementation")
        case True, _:
            return (f"{rel}: implementation must be a list of paths or null (000009)",)
        case False, None:
            return ()
        case False, _:
            return (f"{rel}: implementation goes with status draft or approved only (000009)",)


def _check_meta(ctx: Context, spec: Spec) -> Errors:
    """Check the front matter of one spec.

    Args:
        ctx: The context of the check.
        spec: The spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    raw_id = source(spec.path).split("\n", 2)[1]
    has = set(spec.keys)
    meta = spec.meta
    id_error = error_if(
        raw_id != f'id: "{spec.number}"' and "id" in has,
        f"{rel}: id must be the quoted number of the file name (000009)",
    )
    kind_error = error_if(
        meta.get("kind") != KINDS_BY_PREFIX.get(spec.prefix) and "kind" in has,
        f"{rel}: kind {meta.get('kind')!r} does not match the folder (000004)",
    )
    status_error = error_if(
        spec.status is None and "status" in has,
        f"{rel}: status {meta.get('status')!r} is not a valid status (000010)",
    )
    date_error = error_if(
        not _real_date(str(meta.get("updated"))) and "updated" in has,
        f"{rel}: updated must be YYYY-MM-DD (000009)",
    )
    links = (
        *_check_kind_keys(ctx, spec),
        *_check_links(ctx, spec, "protocols", "P", "000032"),
        *_check_links(ctx, spec, "structures", "U", "000039"),
    )
    values = (*id_error, *kind_error, *status_error, *date_error)
    return (*_key_errors(rel, spec.keys), *values, *links, *_check_paths(ctx, spec))


def _check_paths(ctx: Context, spec: Spec) -> Errors:
    """Check the paths of `tests`, `implementation` and `scope` of one spec.

    Args:
        ctx: The context of the check.
        spec: The spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    tests = tuple(
        f"{rel}: tests entry {entry!r} names no test file (000009)"
        for entry in spec.entries("tests") or ()
        if not _test_file(ctx.project.root, entry)
    )
    scope = (
        _paths(ctx, spec, "scope")
        if spec.entries("scope") or "scope" not in spec.keys
        else (f"{rel}: scope must be a list of paths (000009)",)
    )
    return (*tests, *_check_implementation(ctx, spec), *scope)


def _key_errors(rel: str, keys: tuple[str, ...]) -> Errors:
    """Check the keys of a front matter and their order (spec 000009, 000113).

    Args:
        rel: Where the spec is.
        keys: The keys in the order of the file.

    Returns:
        One error for each key that is missing or unknown, else one error for the first key that
        is not in its place, with the right order.
    """
    order = tuple(k for k in _KEYS if k in keys)
    unknown = tuple(k for k in keys if k not in _KEYS)
    missing_keys = tuple(k for k in _KEYS if k in _REQUIRED and k not in keys)
    wrong = next((k for k, want in zip(keys, order, strict=False) if k != want), None)
    place = error_if(
        wrong is not None and not unknown,
        f"{rel}: front matter key {wrong!r} is not in its place;"
        f" the order is {', '.join(order)} (000009)",
    )
    return (
        *(f"{rel}: the front matter has no key {k} (000009)" for k in missing_keys),
        *(f"{rel}: front matter key {k!r} is no key of a spec (000113)" for k in unknown),
        *place,
    )


def _check_kind_keys(ctx: Context, spec: Spec) -> Errors:
    """Check the keys that only one kind has: `version`, `media_type` and `diagram`.

    Args:
        ctx: The context of the check.
        spec: The spec.

    Returns:
        The errors.
    """
    rel, meta = where(ctx.project, spec), spec.meta
    pairs = (("version", "P"), ("media_type", "P"), ("diagram", "U"))
    missing_keys = tuple(
        f"{rel}: a {KINDS_BY_PREFIX[prefix]} spec must have {key} (000009)"
        for key, prefix in pairs
        if spec.prefix == prefix and key not in meta
    )
    other_keys = tuple(
        f"{rel}: {key} goes with kind {KINDS_BY_PREFIX[prefix]} only (000009)"
        for key, prefix in pairs
        if spec.prefix != prefix and key in meta
    )
    version = error_if(
        "version" in meta and not VERSION.match(str(meta["version"])),
        f"{rel}: version must be a whole number from 1 (000030)",
    )
    media = error_if(
        "media_type" in meta and not _MEDIA_TYPE.match(str(meta["media_type"])),
        f"{rel}: media_type {meta.get('media_type')!r} is no media type (000009)",
    )
    diagram = error_if(
        "diagram" in meta and meta["diagram"] not in DIAGRAMS,
        f"{rel}: diagram must be one of {', '.join(DIAGRAMS)} (000187)",
    )
    return (*missing_keys, *other_keys, *version, *media, *diagram)


def _link_error(ctx: Context, rel: str, key: str, entry: str, prefix: str, rule: str) -> Errors:
    """Check one entry of `protocols` or `structures`.

    Args:
        ctx: The context of the check.
        rel: The path of the spec.
        key: The key of the front matter.
        entry: The short form of the linked spec.
        prefix: The kind letter that the linked spec must have.
        rule: The number of the rule for the message.

    Returns:
        The errors.
    """
    target = ctx.local.get(entry)
    match target:
        case None:
            return (f"{rel}: {key} entry {entry!r} names no spec; use the number ({rule})",)
        case Spec() if target.prefix != prefix:
            return (
                f"{rel}: {key} entry {entry!r} names no {KINDS_BY_PREFIX[prefix]} spec ({rule})",
            )
        case Spec() if target.status not in IN_FORCE:
            return (f"{rel}: {key} entry {entry!r} is not in force ({rule})",)
        case Spec():
            return ()


def _check_links(ctx: Context, spec: Spec, key: str, prefix: str, rule: str) -> Errors:
    """Check a list of linked specs, such as `protocols` or `structures`.

    Args:
        ctx: The context of the check.
        spec: The spec.
        key: The key of the front matter.
        prefix: The kind letter that each linked spec must have.
        rule: The number of the rule for the message.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    value = spec.entries(key)
    if value is None:
        return ()
    kind_error = (
        (f"{rel}: {key} goes with an F or NF spec only ({rule})",)
        if spec.prefix not in ("F", "NF")
        else ()
    )
    if not value:
        return (*kind_error, f"{rel}: {key} must be a list of spec numbers ({rule})")
    twice = error_if(len(set(value)) != len(value), f"{rel}: {key} lists a spec two times ({rule})")
    entries = tuple(e for entry in value for e in _link_error(ctx, rel, key, entry, prefix, rule))
    return (*kind_error, *entries, *twice)


def _check_body(ctx: Context, spec: Spec) -> Errors:
    """Check the headings, the labels, `must` and the references to rules.

    Args:
        ctx: The context of the check.
        spec: The spec.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    labels = _LABEL.findall(spec.body)
    rule_text = _LABEL.split(spec.body, maxsplit=1)[0]
    label_error = error_if(
        labels not in ([], ["Reason"], ["Test"], ["Reason", "Test"]),
        f"{rel}: labels must be Reason, then Test, once each (000015)",
    )
    must_error = error_if(
        spec.status in IN_FORCE and not _MUST.search(rule_text),
        f"{rel}: the rule text has no must or must not (000021)",
    )
    sections = _SECTION_CHECKS.get(spec.prefix, check_plain)(ctx, spec)
    texts = _text_errors(ctx, rel, prose(spec.body), markdown=True)
    return (*sections, *label_error, *must_error, *texts)


def _text_errors(ctx: Context, rel: str, text: str, *, markdown: bool) -> Errors:
    """Check the references to rules in a text (spec 000017, 000047).

    Args:
        ctx: The context of the check.
        rel: Where the text is.
        text: The text, for Markdown without the parts that the rule does not cover.
        markdown: True for a Markdown file, which must not hold the long form of a foreign rule.

    Returns:
        The errors.
    """
    old = tuple(
        f"{rel}: use (spec {ref}) in place of §{ref} (000017)" for ref in old_references(text)
    )
    bad = tuple(
        f"{rel}: {ref} must hold only short forms of rules, with ', ' between them (000017)"
        for ref in bad_references(text)
    )
    long = tuple(
        f"{rel}: use the short form {repo}:{rule[-6:]} (000047)"
        for repo, rule in (_FOREIGN_LONG_REF.findall(text) if markdown else ())
    )
    named = tuple(e for ref in dict.fromkeys(references(text)) for e in _ref_error(ctx, rel, ref))
    return (*old, *bad, *long, *named)


def _ref_error(ctx: Context, rel: str, ref: str) -> Errors:
    """Check one short form in a reference.

    Args:
        ctx: The context of the check.
        rel: Where the reference is.
        ref: The short form.

    Returns:
        The errors.
    """
    short, at = without_ref(ref)
    repo = short.rpartition(":")[0]
    match at:
        case None if repo:
            return _foreign_error(rel, short, ctx.foreign)
        case None:
            return _local_error(ctx, rel, short)
        case _ if repo:
            same = ctx.project.config.upstream.get(repo) == at
            return _foreign_error(rel, short, ctx.foreign) if same else ()
        case _:
            return _at_ref_error(ctx.project, rel, short, at)


def _at_ref_error(project: Project, rel: str, number: str, at: str) -> Errors:
    """Check one reference to a rule of the project at a ref (spec 000407).

    Args:
        project: The project.
        rel: Where the reference is.
        number: The number of the rule.
        at: The ref.

    Returns:
        The errors. A ref that git does not know gives a warning elsewhere, not an error.
    """
    found = commit(project.root, at)
    specs = project.specs_dir.relative_to(project.root).as_posix()
    status = status_at(project.root, specs, found, number) if found else Status.DRAFT
    match status:
        case None:
            return (f"{rel}: @{at}:{number} names no rule of the project at {at} (000047)",)
        case _ if status in IN_FORCE:
            return ()
        case "":
            return (f"{rel}: @{at}:{number} names a rule without a valid status at {at} (000047)",)
        case _:
            return (
                f"{rel}: @{at}:{number} names a rule with the status {status} at {at} (000047)",
            )


def _local_error(ctx: Context, rel: str, number: str) -> Errors:
    """Check one reference to a rule of the project (spec 000047).

    Args:
        ctx: The context of the check.
        rel: Where the reference is.
        number: The number of the rule.

    Returns:
        The errors.
    """
    match ctx.local.get(number):
        case None:
            return (f"{rel}: {number} names no rule of the project (000047)",)
        case spec if spec.status in IN_FORCE:
            return ()
        case spec if spec.status is None:
            return (f"{rel}: {number} names a rule without a valid status (000047)",)
        case spec:
            return (f"{rel}: {number} names a rule with the status {spec.status} (000047)",)


def _foreign_error(rel: str, ref: str, foreign: Mapping[str, Status | None]) -> Errors:
    """Check one reference to a rule of a different repository.

    Args:
        rel: Where the reference is.
        ref: The short form of the reference.
        foreign: The status of each rule of the copies.

    Returns:
        The errors.
    """
    if ref not in foreign:
        return (f"{rel}: {ref} names no rule in specs/.upstream/ (000047)",)
    match foreign[ref]:
        case Status.REPLACED if rel.startswith(_SKILLS):
            return (
                f"{rel}: {ref} names a rule that a project spec replaces;"
                " run spezi install (000049)",
            )
        case Status.REPLACED:
            return (f"{rel}: {ref} names a rule that a project spec replaces (000049)",)
        case status if status in IN_FORCE:
            return ()
        case _:
            return (f"{rel}: {ref} names a rule that is not in force (000049)",)


def _replaces_entry(
    ctx: Context, spec: Spec, entry: str, foreign: Mapping[str, Status | None]
) -> Errors:
    """Check one entry of `replaces`.

    Args:
        ctx: The context of the check.
        spec: The spec that replaces.
        entry: The short form of the replaced rule.
        foreign: The status of each rule of the copies, before `replaces`.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    target = ctx.local.get(entry)
    match SHORT.match(entry):
        case None:
            return (f"{rel}: replaces entry {entry!r} is not a short form (000047)",)
        case _ if entry == spec.number:
            return (f"{rel}: replaces entry {entry!r} names the spec itself (000009)",)
        case m if m.group(1):
            return (
                ()
                if entry in foreign
                else (
                    f"{rel}: replaces entry {entry!r} names no rule in specs/.upstream/ (000047)",
                )
            )
        case _ if target is None:
            return (f"{rel}: replaces entry {entry!r} names no spec (000009)",)
        case _ if target.status != Status.REPLACED:
            return (
                f"{rel}: replaces entry {entry!r} names a rule without status replaced (000010)",
            )
        case _ if spec.number not in (target.entries("replaced_by") or ()):
            return (f"{where(ctx.project, target)}: replaced_by must name {spec.number} (000010)",)
        case _:
            return ()


def _replaced_by_entry(ctx: Context, spec: Spec, entry: str) -> Errors:
    """Check one entry of `replaced_by`.

    Args:
        ctx: The context of the check.
        spec: The replaced spec.
        entry: The number of the spec that replaces it.

    Returns:
        The errors.
    """
    rel = where(ctx.project, spec)
    target = ctx.local.get(entry)
    match target:
        case None:
            return (
                f"{rel}: replaced_by entry {entry!r} names no spec of this repository (000009)",
            )
        case Spec() if (
            spec.number not in (target.entries("replaces") or ()) or target.status not in IN_FORCE
        ):
            return (f"{rel}: {entry} is not in force or does not name it in replaces (000010)",)
        case Spec():
            return ()


def _check_replaces(
    ctx: Context, specs: tuple[Spec, ...], foreign: Mapping[str, Status | None]
) -> Errors:
    """Check `replaces`, `replaced_by` and the status `replaced` (spec 000009, 000010, 000049).

    Args:
        ctx: The context of the check.
        specs: The specs of the project.
        foreign: The status of each rule of the copies, before `replaces`.

    Returns:
        The errors.
    """
    replacing = tuple(s for s in specs if s.entries("replaces") is not None)
    return (*_replacing_errors(ctx, replacing, foreign), *_replaced_errors(ctx, specs))


def _replacing_errors(
    ctx: Context, replacing: tuple[Spec, ...], foreign: Mapping[str, Status | None]
) -> Errors:
    """Check the specs with `replaces` (spec 000009, 000049).

    Args:
        ctx: The context of the check.
        replacing: The specs with `replaces`.
        foreign: The status of each rule of the copies, before `replaces`.

    Returns:
        The errors.
    """
    empty = tuple(
        f"{where(ctx.project, s)}: replaces must be a list of rule IDs (000009)"
        for s in replacing
        if not s.entries("replaces")
    )
    status = tuple(
        f"{where(ctx.project, s)}: replaces goes with status draft or approved only (000009)"
        for s in replacing
        if s.status not in IN_FORCE
    )
    entries = tuple(
        e
        for s in replacing
        if s.status in IN_FORCE
        for entry in s.entries("replaces") or ()
        for e in _replaces_entry(ctx, s, entry, foreign)
    )
    return (*empty, *status, *entries)


def _replaced_errors(ctx: Context, specs: tuple[Spec, ...]) -> Errors:
    """Check `replaced_by` and the status `replaced` (spec 000009, 000010).

    Args:
        ctx: The context of the check.
        specs: The specs of the project.

    Returns:
        The errors.
    """
    named = frozenset(e for s in specs if s.status in IN_FORCE for e in s.entries("replaces") or ())
    replaced = tuple(s for s in specs if s.status == Status.REPLACED)
    other = tuple(
        f"{where(ctx.project, s)}: replaced_by goes with status replaced only (000009)"
        for s in specs
        if s.status != Status.REPLACED and s.entries("replaced_by") is not None
    )
    unnamed = tuple(
        f"{where(ctx.project, s)}: status replaced, but no spec in force names it in"
        " replaces (000010)"
        for s in replaced
        if s.number not in named
    )
    empty = tuple(
        f"{where(ctx.project, s)}: replaced_by must be a list of rule numbers (000009)"
        for s in replaced
        if s.entries("replaced_by") == ()
    )
    entries = tuple(
        e
        for s in replaced
        for entry in s.entries("replaced_by") or ()
        for e in _replaced_by_entry(ctx, s, entry)
    )
    return (*other, *unnamed, *empty, *entries)


def _upstream_errors(project: Project) -> Errors:
    """Check that `spezi.toml` and the copies below `specs/.upstream/` agree (spec 000048).

    Args:
        project: The project.

    Returns:
        The errors.
    """
    upstream = project.config.upstream
    copies = project.copies()
    loose = tuple(
        f"specs/.upstream/{repo}: no repository of this name in spezi.toml or in a list"
        " transitive (000048)"
        for repo in sorted(copies - kept(project))
    )
    names = tuple(
        f"spezi.toml: upstream {repo!r} is not <host>/<group>/.../<repo> (000047)"
        for repo in sorted(upstream)
        if not re.fullmatch(REPO, repo)
    )
    refs = tuple(
        f"spezi.toml: upstream {repo!r} must have ref (000048)"
        for repo, ref in sorted(upstream.items())
        if ref is None
    )
    no_copy = tuple(
        f"spezi.toml: upstream {repo!r} has no copy in specs/.upstream/; run spezi install (000048)"
        for repo in sorted(upstream)
        if repo not in copies
    )
    included = tuple(
        e
        for repo, include in sorted(project.config.include.items())
        if include and repo in copies
        for e in _include_errors(project, repo, include)
    )
    attribute = error_if(
        project.needs_attribute(),
        f"{ATTRIBUTES_NAME}: the line {UPSTREAM_ATTRIBUTE!r} is missing; run spezi install"
        " (000048)",
    )
    transitive = _transitive_errors(project, wanted(project), copies)
    return (*loose, *names, *refs, *no_copy, *included, *transitive, *attribute)


def _transitive_errors(
    project: Project, want: Mapping[str, Wanted], copies: frozenset[str]
) -> Errors:
    """Check the copies of the transitive upstreams (spec 000092).

    Args:
        project: The project.
        want: The wanted copy of each transitive upstream without a conflict.
        copies: The repositories with a copy.

    Returns:
        The errors.
    """
    not_locked = tuple(
        f"spezi.toml: transitive {name!r} of {direct!r} is not in"
        f" specs/.upstream/{direct}/{LOCK_NAME} (000092)"
        for name, direct in missing(project)
    )
    conflicting = tuple(
        f"spezi.toml: {name!r} has different commits in the {LOCK_NAME} of"
        f" {' and '.join(map(repr, directs))}; add a table for it to spezi.toml (000181)"
        for name, directs in sorted(conflicts(project).items())
    )
    no_copy = tuple(
        f"spezi.toml: transitive {name!r} has no copy in specs/.upstream/; run spezi install"
        " (000092)"
        for name in sorted(want)
        if name not in copies
    )
    with_lock = tuple(
        f"specs/.upstream/{name}/{LOCK_NAME}: the copy of a transitive upstream must not"
        " hold it; run spezi install (000092)"
        for name in sorted(want)
        if (project.upstream_dir / name / LOCK_NAME).is_file()
    )
    included = tuple(
        e
        for name, w in sorted(want.items())
        if w.include and name in copies
        for e in _include_errors(project, name, w.include)
    )
    return (*not_locked, *conflicting, *no_copy, *with_lock, *included)


def _lock_errors(project: Project) -> Errors:
    """Check that `spezi.lock`, `spezi.toml` and the copies agree (spec 000082).

    Args:
        project: The project.

    Returns:
        The errors.
    """
    broken = lock_error(project.root)
    if broken is not None:
        return (f"{LOCK_NAME}: no valid TOML: {broken}; run spezi install (000082)",)
    lock = read_lock(project.root)
    upstream = project.config.upstream
    want = wanted(project)
    absent = tuple(
        f"{LOCK_NAME}: no entry for {repo!r}; run spezi install (000082)"
        for repo in sorted({*upstream, *want})
        if repo not in lock
    )
    extra = tuple(
        f"{LOCK_NAME}: {repo!r} is not in spezi.toml or in a list transitive;"
        " run spezi install (000082)"
        for repo in sorted(set(lock) - kept(project))
    )
    transitive = tuple(
        f"{LOCK_NAME}: {repo!r} does not agree with the {LOCK_NAME} of {', '.join(w.via)};"
        " run spezi install (000082)"
        for repo, w in sorted(want.items())
        if (entry := lock.get(repo)) is not None
        and (entry.commit, entry.include, entry.via) != (w.commit, w.include, w.via)
    )
    direct = tuple(
        f"{LOCK_NAME}: {repo!r} does not agree with ref or include in spezi.toml;"
        " run spezi install (000082)"
        for repo, entry in sorted(lock.items())
        if repo in upstream and not _lock_agrees(project, repo, entry)
    )
    hashes = tuple(
        f"specs/.upstream/{repo}: the copy does not agree with its hash in {LOCK_NAME};"
        " run spezi install (000048)"
        for repo, entry in sorted(lock.items())
        if repo in project.copies() and tree_hash(project.upstream_dir / repo) != entry.hash
    )
    return (*absent, *extra, *transitive, *direct, *hashes)


def _lock_agrees(project: Project, repo: str, entry: Locked) -> bool:
    """Tell if the entry of a direct upstream in `spezi.lock` has the ref and include of spezi.toml.

    Args:
        project: The project.
        repo: The repository.
        entry: Its entry in `spezi.lock`.

    Returns:
        True when the entry agrees.
    """
    include = tuple(sorted({f.strip("/") for f in project.config.include.get(repo, ())}))
    return entry.ref == project.config.upstream[repo] and entry.include == include


def _include_errors(project: Project, repo: str, include: tuple[str, ...]) -> Errors:
    """Check that the copy of one repository holds the folders of `include` and nothing else.

    Args:
        project: The project.
        repo: The repository.
        include: The folders of `include` in `spezi.toml`.

    Returns:
        The errors.
    """
    root = project.upstream_dir / repo
    folders = tuple(f.strip("/") for f in include)
    absent = tuple(
        f"spezi.toml: include {f!r} of {repo!r} is not in the copy; run spezi install (000048)"
        for f in folders
        if not (root / f).is_dir()
    )
    files = (p.relative_to(root).as_posix() for p in sorted(root.rglob("*")) if p.is_file())
    extra = tuple(
        f"specs/.upstream/{repo}/{rel}: not in include of spezi.toml; run spezi install (000048)"
        for rel in files
        if rel != LOCK_NAME and not any(rel.startswith(f"{f}/") for f in folders)
    )
    return (*absent, *extra)


def nested(root: Path, path: Path) -> bool:
    """Return True for a file in a folder with its own `.git` below the root (spec 000406).

    Args:
        root: The root of the project.
        path: The absolute path of the file.

    Returns:
        True for a file of a nested git repository, for example a git submodule.
    """
    return any((p / ".git").exists() for p in path.parents if p != root and p.is_relative_to(root))


def _code_files(project: Project) -> Iterable[Path]:
    """Return the code files of `code_dirs`, without a nested git repository (spec 000406).

    Args:
        project: The project.

    Returns:
        The files.
    """
    return (
        path
        for folder in project.config.code_dirs
        for path in sorted((project.root / folder).rglob("*"))
        if path.is_file()
        and path.suffix in project.config.code_suffixes
        and "node_modules" not in path.parts
        and not nested(project.root, path)
    )


def _code_refs(ctx: Context) -> Errors:
    """Check the references to rules in the code (spec 000017, 000047).

    Args:
        ctx: The context of the check.

    Returns:
        The errors.
    """
    return tuple(
        e
        for p in _code_files(ctx.project)
        for e in _text_errors(
            ctx, p.relative_to(ctx.project.root).as_posix(), source(p, "ignore"), markdown=False
        )
    )


def _markdown_refs(ctx: Context, specs: Iterable[Spec]) -> Errors:
    """Check the references to rules in each Markdown file that is no spec (spec 000017).

    Args:
        ctx: The context of the check.
        specs: The specs of the project, which the check of the body covers.

    Returns:
        The errors.
    """
    return tuple(
        e
        for rel, text in _other_markdown(ctx.project, specs)
        for e in _text_errors(ctx, rel, text, markdown=True)
    )


def _other_markdown(project: Project, specs: Iterable[Spec]) -> Iterable[tuple[str, str]]:
    """Return each Markdown file that git tracks and that is no spec and no copy (spec 000017).

    Args:
        project: The project.
        specs: The specs of the project.

    Returns:
        The path and the prose of each file.
    """
    root = project.root
    skip = frozenset(s.path.relative_to(root).as_posix() for s in specs)
    upstream = project.upstream_dir.relative_to(root).as_posix()
    return (
        (rel, prose(source(root / rel, "ignore"), rel))
        for rel in markdown_files(root)
        if rel not in skip and not rel.startswith(f"{upstream}/")
    )


def _names_a_rule(ctx: Context, ref: str) -> bool:
    """Return True when a number or a foreign short form names a rule (spec 000130).

    Args:
        ctx: The context of the check.
        ref: The number or the foreign short form.

    Returns:
        True for a rule of the project or of a copy.
    """
    short = without_ref(ref)[0]
    repo, _, number = short.rpartition(":")
    return (
        short in ctx.foreign
        if repo
        else number in ctx.local or any(k.rpartition(":")[2] == number for k in ctx.foreign)
    )


def _bare_findings(ctx: Context, specs: tuple[Spec, ...]) -> Errors:
    """Return the warning for each rule number outside `(spec ...)` in Markdown (spec 000130).

    Args:
        ctx: The context of the check.
        specs: The specs of the project.

    Returns:
        The warning lines.
    """
    texts = (
        *((where(ctx.project, s), prose(s.body)) for s in specs),
        *_other_markdown(ctx.project, specs),
    )
    return tuple(
        _with_line(
            ctx.project.root, f"{rel}: a rule number must stand in (spec ...): '{ref}' (000130)"
        ).replace(": a rule number", ": warning: a rule number", 1)
        for rel, text in texts
        for ref in dict.fromkeys(bare_numbers(text))
        if _names_a_rule(ctx, ref)
    )


def _break_findings(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return the warning for each line break inside a sentence of a Markdown file (spec 000405).

    Args:
        project: The project.
        specs: The rules of the project.

    Returns:
        The warning lines.
    """
    root = project.root
    upstream = project.upstream_dir.relative_to(root).as_posix()
    own = (where(project, s) for s in specs)
    tracked = (rel for rel in markdown_files(root) if not rel.startswith(f"{upstream}/"))
    return tuple(
        f"{rel}:{number}: warning: a line break must not stand inside a sentence (000405)"
        for rel in dict.fromkeys((*own, *tracked))
        for number in breaks(source(root / rel, "ignore"), rel)
    )


def _unknown_refs(ctx: Context, specs: tuple[Spec, ...]) -> Errors:
    """Return a warning for each reference to a rule of the project at an unknown ref (000407).

    Args:
        ctx: The context of the check.
        specs: The rules of the project.

    Returns:
        The warning lines.
    """
    root = ctx.project.root
    texts = (
        *((where(ctx.project, s), prose(source(s.path, "ignore"))) for s in specs),
        *_other_markdown(ctx.project, specs),
        *((p.relative_to(root).as_posix(), source(p, "ignore")) for p in _code_files(ctx.project)),
    )
    return tuple(
        f"{rel}:{text.count(chr(10), 0, item.start) + 1}: warning: git does not know the ref"
        f" {at!r} of (spec {item.text}) (000047)"
        for rel, text in texts
        for item in items(text)
        if ITEM.fullmatch(item.text) and item.text.startswith("@")
        for at in (without_ref(item.text)[1] or "",)
        if commit(root, at) is None
    )


def _project_files(project: Project) -> Iterable[Path]:
    """Return the files that `spezi init` and `spezi update` copy into a project (spec 000094).

    Args:
        project: The project.

    Returns:
        The skills, the templates and the files below `src/spezi/data/`, sorted.
    """
    skills = sorted((project.root / ".claude" / "skills").glob("spezi-*"))
    folders = (*skills, project.templates_dir, project.root / "src" / "spezi" / "data")
    return (path for folder in folders for path in sorted(folder.rglob("*")) if path.is_file())


def _in_own(ctx: Context, spec: Spec) -> bool:
    """Return True when a rule of the project is below a folder of `own`.

    Args:
        ctx: The context of the check.
        spec: The rule of the project.

    Returns:
        True for a rule below a folder of `own` (spec 000159).
    """
    rel = spec.path.relative_to(ctx.project.specs_dir).as_posix()
    return any(rel.startswith(f"{o.strip('/')}/") for o in ctx.project.config.own)


def _copied_specs(ctx: Context) -> Iterable[Path]:
    """Return the rules of the project that a copy of the project holds (spec 000094).

    Args:
        ctx: The context of the check.

    Returns:
        The files of the rules outside the folders of `own`, sorted.
    """
    return sorted(spec.path for spec in ctx.local.values() if not _in_own(ctx, spec))


def _own_rule(ctx: Context, ref: str) -> bool:
    """Return True when a short form names a rule of the project in a folder of `own`.

    Args:
        ctx: The context of the check.
        ref: The short form.

    Returns:
        True for a rule below a folder of `own` (spec 000048).
    """
    repo, _, number = without_ref(ref)[0].rpartition(":")
    spec = ctx.local.get(number) if repo in ("", ctx.project.config.repo) else None
    return spec is not None and _in_own(ctx, spec)


def _own_refs(ctx: Context) -> Errors:
    """Check the files for projects for references to rules of `own` (spec 000094).

    Args:
        ctx: The context of the check.

    Returns:
        One error for each reference, as `<path>:<line>: <message>`.
    """
    texts = (
        (rel, prose(text, rel) if path.suffix == ".md" else text)
        for path in (*_project_files(ctx.project), *_copied_specs(ctx))
        for rel, text in ((path.relative_to(ctx.project.root).as_posix(), source(path, "ignore")),)
    )
    return tuple(
        f"{rel}:{text.count(chr(10), 0, item.start) + 1}: (spec {item.text}) names a rule of own"
        for rel, text in texts
        for item in items(text)
        if ITEM.fullmatch(item.text) and _own_rule(ctx, item.text)
    )


def _git(project: Project, *args: str) -> str | None:
    """Run git in the project and return its output, or None when it fails.

    Args:
        project: The project.
        *args: The arguments of git.

    Returns:
        The output, or None.
    """
    try:
        return subprocess.run(
            ["git", *args], cwd=project.root, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def git_numbers(project: Project, ref: str) -> Mapping[str, str] | None:
    """Return number to spec path of the rules of the project at a git ref (spec 000013).

    The copies of different repositories keep their own numbers (spec 000047), so the files below
    a hidden folder of `specs/` do not count, and neither do the schema files.

    Args:
        project: The project.
        ref: The git ref.

    Returns:
        The paths by number, or None when git cannot read the ref.
    """
    out = _git(project, "ls-tree", "-r", "--name-only", ref, "--", "specs")
    return (
        None
        if out is None
        else {
            Path(line).name[:6]: line
            for line in out.splitlines()
            if FILE_NAME.match(Path(line).name) and not hidden(Path(line).relative_to("specs"))
        }
    )


def _base_errors(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return the numbers that the base branch gave to a different spec (spec 000013).

    A number collides when the base branch added it after the branch left the base branch, and
    the working tree has it at a different path. A checkout without the ref checks nothing.

    Args:
        project: The project.
        specs: The specs of the project.

    Returns:
        The errors.
    """
    base_ref = project.config.base_ref
    fork_ref = (_git(project, "merge-base", "HEAD", base_ref) or "").strip()
    base = git_numbers(project, base_ref) if fork_ref else None
    fork = git_numbers(project, fork_ref) if fork_ref else None
    if base is None or fork is None:
        return ()
    return tuple(
        f"{where(project, s)}: number {s.number} is {base[s.number]} on {base_ref}; give the"
        " spec a new number (000123)"
        for s in sorted(specs, key=lambda s: s.number)
        if s.number in base
        and s.number not in fork
        and base[s.number] != s.path.relative_to(project.root).as_posix()
    )


def _number_errors(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return an error for each number that two specs use (spec 000013).

    Args:
        project: The project.
        specs: The specs of the project.

    Returns:
        The errors.
    """
    first = {s.number: s for s in reversed(specs)}
    return tuple(
        f"{where(project, s)}: number used by {where(project, first[s.number])} (000013)"
        for s in specs
        if first[s.number] is not s
    )


def _schema_errors(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return an error for each schema file that no protocol spec owns (spec 000028).

    Args:
        project: The project.
        specs: The specs of the project.

    Returns:
        The errors.
    """
    owned = frozenset(schema_path(s.path) for s in specs if s.prefix == "P")
    folder = project.specs_dir / "protocols"
    return tuple(
        f"{p.relative_to(project.root).as_posix()}: no protocol spec owns this schema file (000028)"
        for p in (sorted(folder.rglob("*.json")) if folder.is_dir() else ())
        if p not in owned
    )


def _foreign_status(
    specs: tuple[Spec, ...], upstream: tuple[Spec, ...]
) -> Mapping[str, Status | None]:
    """Return the status of each rule of the copies by short form (spec 000049).

    A rule that a spec of the project in force names in `replaces` gets the status `replaced`.

    Args:
        specs: The specs of the project.
        upstream: The specs of the copies.

    Returns:
        The status by short form.
    """
    replaced = frozenset(
        e for s in specs if s.status in IN_FORCE for e in s.entries("replaces") or () if ":" in e
    )
    return {s.short: Status.REPLACED if s.short in replaced else s.status for s in upstream}


def _read(path: Path) -> str | None:
    """Return the text of a file, or None when it does not exist.

    Args:
        path: The file.

    Returns:
        The text, or None.
    """
    return source(path) if path.is_file() else None


def _line(text: str, message: str) -> int:
    """Return the line that an error names (spec 000215).

    Args:
        text: The text of the file.
        message: The error without the path.

    Returns:
        The first line of an entry or a reference of the message. A line that starts with the
        entry and `:`, or a TOML table with the entry, comes first. Then come the lines from the
        front matter key at the start of the message. Else it is the line of this key, else 1.
    """
    lines = tuple(enumerate(text.splitlines(), 1))
    key = message.split(" ", 1)[0]
    start = next((n for n, line in lines if key in _KEYS and line.startswith(f"{key}:")), None)
    named = _LIST.sub("", message)
    needles = (*_QUOTED.findall(named), *_NAMED_REF.findall(named), *_NO_RULE.findall(named))
    tries = ((lines, _starts_with), (lines[start - 1 :] if start else (), _has), (lines, _has))
    found = (
        n for needle in needles for group, hit in tries for n, line in group if hit(line, needle)
    )
    return next(found, start or 1)


def _starts_with(line: str, needle: str) -> bool:
    """Tell if a line is the key `needle` or a TOML table with `needle` in its name.

    Args:
        line: The line.
        needle: The entry of the error.

    Returns:
        True for `<needle>:` at the start, or for a line `[...]` with the entry in quotes.
    """
    return line.startswith(f"{needle}:") or (
        line.startswith("[") and line.rstrip().endswith("]") and f'"{needle}"' in line
    )


def _has(line: str, needle: str) -> bool:
    """Tell if a line holds the entry of an error.

    Args:
        line: The line.
        needle: The entry of the error.

    Returns:
        True when the line holds the entry.
    """
    return needle in line


def _with_line(root: Path, error: str) -> str:
    """Add the line to an error of a file, as `<path>:<line>: <message>` (spec 000065).

    Args:
        root: The root of the project.
        error: The error as `<path>: <message>`.

    Returns:
        The error with the line, or the same error for a folder or a missing file.
    """
    rel, message = split_path(error)
    path = root / plain_path(rel)
    return (
        f"{rel}:{_line(source(path, 'ignore'), message)}: {message}"
        if message and path.is_file()
        else error
    )


@dataclass(frozen=True, slots=True)
class Count:
    """The counts of a check (spec 000065).

    Attributes:
        specs: The rules of the project.
        upstream: The rules of the copies below `specs/.upstream/`.
    """

    specs: int
    upstream: int


def summary(count: Count, errors: Errors, warnings: Errors) -> str:
    """Return the last line of the check (spec 000065).

    Args:
        count: The counts.
        errors: The errors.
        warnings: The warnings (spec 000093).

    Returns:
        The line, for example `0 specs, 89 upstream, 0 errors, 0 warnings`.
    """
    return (
        f"{count.specs} specs, {count.upstream} upstream, {len(errors)} errors,"
        f" {len(warnings)} warnings"
    )


def _body_line(spec: Spec) -> int:
    """Return the count of the lines of a spec file before its body.

    Args:
        spec: The spec.

    Returns:
        The count of lines of the front matter and its two `---` lines.
    """
    text = source(spec.path, "ignore")
    return text[: len(text) - len(spec.body)].count("\n")


def _ste_findings(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return the warnings of the rules of ASD-STE100 (spec 000093).

    Args:
        project: The project.
        specs: The rules of the project.

    Returns:
        The warning lines, or nothing with `ste = false`.
    """
    return tuple(
        f"{where(project, s)}:{_body_line(s) + f.line}: warning: {f.message}"
        for s in (specs if project.config.ste else ())
        for f in findings(s.body)
    )


def _test_findings(project: Project, specs: tuple[Spec, ...]) -> Errors:
    """Return the warning for each entry of `tests` whose function is not in the file (spec 000400).

    Args:
        project: The project.
        specs: The rules of the project.

    Returns:
        The warning lines.
    """
    missing_tests = (
        f"{where(project, s)}: tests entry {entry!r} names no test function (000400)"
        for s in specs
        for entry in s.entries("tests") or ()
        if _test_file(project.root, entry)
        and not _has_function(project.root / entry.split(":")[0], entry.split(":")[1])
    )
    return tuple(
        _with_line(project.root, e).replace(": tests entry", ": warning: tests entry", 1)
        for e in missing_tests
    )


def run(project: Project, *, write: bool) -> tuple[Count, Errors, Errors]:
    """Run every check. With `write`, write the index, its copy and `AGENTS.md` first.

    Args:
        project: The project.
        write: True to write `specs/README.md` and `AGENTS.md`.

    Returns:
        The counts of the rules of the project and of the copies, the errors and the warnings
        (spec 000093).
    """
    commit.cache_clear()
    specs, layout = project.load()
    copied = project.load_upstream()
    foreign = _foreign_status(specs, copied)
    ctx = Context(project, {s.number: s for s in specs}, foreign)
    text = index(project, specs, foreign, copied)
    agents_path = project.root / AGENTS
    upstream = tuple(s for s in copied if foreign.get(s.short) == Status.APPROVED)
    agents_on = project.config.on("agents")
    broken = marker_error(_read(agents_path)) if agents_on else None
    agents = (
        merge(_read(agents_path), block(specs, upstream)) if agents_on and broken is None else None
    )
    if write:
        write_text(project.index_path, text)
    if write and agents is not None:
        write_text(agents_path, agents)
    raw = {s.short: s.status for s in copied}
    warnings = (
        *_test_findings(project, specs),
        *_bare_findings(ctx, specs),
        *_ste_findings(project, specs),
        *_break_findings(project, specs),
        *_unknown_refs(ctx, specs),
        *synonym_findings(project, specs, _body_line),
    )
    readable = partial(cite, repo=project.config.repo, copied=kit_numbers(copied))
    stale_index = error_if(
        _read(project.index_path) != text,
        "specs/README.md: the index is not current; run spezi install (000007)",
    )
    stale_agents = error_if(
        agents is not None and _read(agents_path) != agents,
        f"{AGENTS}: the rules for agents are not current; run spezi install (000079)",
    )
    files = (*layout, *project.copy_errors(), *_upstream_errors(project), *_lock_errors(project))
    rules = (
        *(() if broken is None else (broken,)),
        *_check_replaces(ctx, specs, raw),
        *_number_errors(project, specs),
        *term_errors(project, specs),
        *(e for s in specs for e in (*_check_meta(ctx, s), *_check_body(ctx, s))),
    )
    schemas = (*_base_errors(project, specs), *_schema_errors(project, specs))
    refs = (*_code_refs(ctx), *_markdown_refs(ctx, specs), *_own_refs(ctx))
    errors = (*files, *rules, *schemas, *stale_index, *stale_agents, *refs)
    return (
        Count(len(specs), len(copied)),
        tuple(readable(_with_line(project.root, e)) for e in errors),
        tuple(map(readable, warnings)),
    )
