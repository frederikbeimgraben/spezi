"""Create a new spec from its template (spec 000008)."""

from __future__ import annotations

import datetime
import json
import re
import subprocess
from collections.abc import Mapping
from pathlib import Path

import yaml

from spezi.changes import write_text
from spezi.checks.check import git_numbers
from spezi.checks.sections import SCHEMA_DIALECT, is_json, schema_path
from spezi.errors import SpeziError
from spezi.specs.project import (
    FOLDER,
    FOLDER_BY_KIND,
    KINDS_BY_PREFIX,
    Kind,
    Project,
    hidden,
    parse_front_matter,
    user_key,
)


class _NewError(SpeziError):
    """A new spec cannot be created."""


_NUMBER = re.compile(r"[0-9]{6}(?![0-9])")
"""The number at the start of the name of a spec file."""

_MINIMAL_SCHEMA = json.dumps({"$schema": SCHEMA_DIALECT, "type": "object"}, indent=2) + "\n"

TEMPLATES: Mapping[Kind, str] = {
    Kind.PROTOCOL: "TEMPLATE-protocol.md",
    Kind.STRUCTURE: "TEMPLATE-structure.md",
    Kind.DECISION: "TEMPLATE-decision.md",
    Kind.GLOSSARY: "TEMPLATE-glossary.md",
    Kind.TERM: "TEMPLATE-term.md",
}


def kind_name(kind: str) -> Kind:
    """Return the kind name of a kind name or a kind letter, in upper or lower case.

    Args:
        kind: For example `convention` or `C`.

    Returns:
        The kind name.

    Raises:
        NewError: The kind is unknown.
    """
    found = KINDS_BY_PREFIX.get(kind.upper(), kind.lower())
    if found not in tuple(Kind):
        letters = {name: letter for letter, name in KINDS_BY_PREFIX.items()}
        named = ", ".join(f"{k} ({letters[k]})" for k in Kind if k in letters)
        raise _NewError(f"unknown kind {kind!r}; use one of {named}")
    return Kind(found)


def _git_owner(project: Project) -> str | None:
    """Return the login of `git config <forge>.user`, or of `spezi.user` without a forge, or None.

    Args:
        project: The project.

    Returns:
        The login, or None.
    """
    try:
        out = subprocess.run(
            ["git", "config", user_key(project.config.forge)],
            cwd=project.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return out or None


def _next_number(project: Project) -> str:
    """Return the highest number of the project and the base branch plus one (spec 000013).

    Each file name of `specs/` counts, also of a file that is no valid spec (spec 000220).

    Args:
        project: The project.

    Returns:
        The six-digit number.
    """
    local = (
        p.name[:6]
        for p in project.specs_dir.rglob("*")
        if p.is_file() and _NUMBER.match(p.name) and not hidden(p.relative_to(project.specs_dir))
    )
    base = git_numbers(project, project.config.base_ref) or {}
    return f"{max((int(n) for n in (*local, *base)), default=0) + 1:06d}"


def _scalar(text: str) -> str:
    """Return a value for the front matter that YAML reads back as the same text (spec 000221).

    Args:
        text: The value.

    Returns:
        The text as it is when YAML reads it as the same string, else the text in quotes.
    """
    try:
        same = yaml.safe_load(text) == text and "\n" not in text
    except yaml.YAMLError:
        same = False
    return text if same else json.dumps(text, ensure_ascii=False)


def _fill(
    template: str,
    number: str,
    title: str,
    kind: str,
    owner: str,
    day: str,
    scope: tuple[str, ...] = (),
) -> str:
    """Return the text of a template with the values of the new spec.

    Args:
        template: The text of the template.
        number: The six-digit number.
        title: The title.
        kind: The kind name.
        owner: The login of the owner.
        day: The date as `YYYY-MM-DD`.
        scope: The paths of `scope`, or empty to keep the paths of the template.

    Returns:
        The text of the new spec.
    """
    values = {
        r"^id: .*$": f'id: "{number}"',
        r"^title: .*$": f"title: {_scalar(title)}",
        r"^kind: .*$": f"kind: {kind}",
        r"^owner: .*$": f"owner: {_scalar(owner)}",
        r"^updated: .*$": f"updated: {day}",
    }
    head, sep, body = template.partition("\n---\n")
    filled = "".join(
        next(
            (v + line[len(line.rstrip("\n")) :] for p, v in values.items() if re.match(p, line)),
            line,
        )
        for line in head.splitlines(keepends=True)
    )
    paths = "scope:" + "".join(f"\n  - {_scalar(p)}" for p in scope)
    scoped = (
        re.sub(r"^scope:(?:\n  - .*)*", lambda _: paths, filled, count=1, flags=re.MULTILINE)
        if scope
        else filled
    )
    return (
        scoped + sep + re.sub(r"^# .*$", lambda _: f"# {title}", body, count=1, flags=re.MULTILINE)
    )


def new(
    project: Project,
    kind: str,
    path: str,
    name: str,
    title: str,
    owner: str | None,
    scope: tuple[str, ...],
) -> Path:
    """Create a new spec and return its path.

    Args:
        project: The project.
        kind: The kind name or the kind letter.
        path: `<area>/<topic>`.
        name: The short name of the file, in kebab case.
        title: The title.
        owner: The login of the owner, or None for `git config <forge>.user`.
        scope: The paths of `scope`, from the root of the project (spec 000069).

    Returns:
        The path of the new file.

    Raises:
        NewError: A value is not valid, a scope path does not exist, or no owner is known.
    """
    found = kind_name(kind)
    parts = tuple(path.strip("/").split("/"))
    login = owner or _git_owner(project)
    if len(parts) != 2 or not all(FOLDER.match(p) for p in parts):
        raise _NewError(f"{path!r} must be <area>/<topic> in kebab case (000005)")
    if not FOLDER.match(name):
        raise _NewError(f"{name!r} must be kebab case (000016)")
    missing = tuple(p for p in scope if not (project.root / p).exists())
    if not scope:
        raise _NewError("pass the paths of the rule with --scope <path> (000069)")
    if missing:
        raise _NewError(f"scope path {', '.join(map(repr, missing))} does not exist (000009)")
    if login is None:
        key = user_key(project.config.forge)
        raise _NewError(f"no owner: pass --owner or set git config {key}")
    template = project.templates_dir / TEMPLATES.get(found, "TEMPLATE.md")
    if not template.is_file():
        raise _NewError(f"{template.relative_to(project.root)} does not exist; run spezi update")
    number = _next_number(project)
    target = project.specs_dir / FOLDER_BY_KIND[found] / parts[0] / parts[1] / f"{number}_{name}.md"
    text = _fill(
        template.read_text(encoding="utf-8"),
        number,
        title,
        found,
        login,
        datetime.date.today().isoformat(),
        scope,
    )
    write_text(target, text.replace("NNNNNN_<name>", f"{number}_{name}"))
    if found == Kind.PROTOCOL and _json_template(text):
        write_text(schema_path(target), _MINIMAL_SCHEMA)
    return target


def _json_template(text: str) -> bool:
    """Return True when the `media_type` of a new protocol spec is a JSON format (spec 000028).

    Args:
        text: The text of the new spec.

    Returns:
        True for a JSON format.
    """
    meta = parse_front_matter(text)
    return meta is not None and is_json(meta[0].get("media_type"))
