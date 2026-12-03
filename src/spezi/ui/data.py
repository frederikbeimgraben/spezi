"""The JSON forms of the output of the command `spezi` (spec 000080)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping

from spezi.changes import Mark
from spezi.checks.check import Count
from spezi.errors import SpeziError
from spezi.specs.project import REPO, SHOWN_PATH, Project, Spec, parse_front_matter, plain_path

type Json = None | bool | int | str | list[Json] | dict[str, Json]

_ERROR = re.compile(
    rf"^(?:(?P<file>{SHOWN_PATH})(?::(?P<line>[0-9]+))?: )?"
    rf"(?P<message>.*?)(?: \((?P<rule>(?:{REPO}:)?[0-9]{{6}})\))?$",
    re.DOTALL,
)


def dumps(value: Json) -> str:
    """Return a JSON value as text, indented with two spaces.

    Args:
        value: The value.

    Returns:
        The text with a newline at the end.
    """
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def rule(project: Project, spec: Spec) -> Json:
    """Return one rule as in `spezi list`, with its path.

    Args:
        project: The project.
        spec: The spec.

    Returns:
        The object.
    """
    return {
        "kind": spec.prefix,
        "id": spec.short,
        "status": spec.status,
        "title": spec.title,
        "path": spec.path.resolve().relative_to(project.root.resolve()).as_posix(),
    }


def _value(value: str | tuple[str, ...]) -> Json:
    """Return one value of the front matter as JSON.

    Args:
        value: The value.

    Returns:
        A list for a list, None for `null`, else the text.
    """
    match value:
        case tuple():
            return list(value)
        case "null":
            return None
        case _:
            return value


def text_at(path: str, text: str) -> Json:
    """Return the text of a spec file at a ref with its front matter as an object and its body.

    Args:
        path: The path of the file below the root.
        text: The text of the file (spec 000071).

    Returns:
        The object.
    """
    try:
        parsed = parse_front_matter(text)
    except SpeziError:
        parsed = None
    meta, keys, body = parsed or ({}, (), text)
    return {
        "path": path,
        "meta": {key: _value(meta[key]) for key in keys if key in meta},
        "body": body,
    }


def error(line: str) -> Json:
    """Return one error of the check as an object with its file, line, message and rule.

    Args:
        line: The error line.

    Returns:
        The object. `file`, `line` or `rule` is None when the error has none.
    """
    found = _ERROR.match(line)
    return {
        "file": plain_path(found["file"]) if found and found["file"] else None,
        "line": int(found["line"]) if found and found["line"] else None,
        "message": found["message"] if found else line,
        "rule": found["rule"] if found else None,
    }


def report(count: Count, errors: tuple[str, ...], warnings: tuple[str, ...]) -> dict[str, Json]:
    """Return the report of the check.

    Args:
        count: The counts of the rules of the project and of the copies.
        errors: The error lines.
        warnings: The warning lines (spec 000093).

    Returns:
        The object.
    """
    return {
        "specs": count.specs,
        "upstream": count.upstream,
        "errors": [error(e) for e in errors],
        "warnings": [error(w.replace(": warning: ", ": ", 1)) for w in warnings],
    }


def changed(lines: tuple[tuple[Mark, str], ...]) -> Json:
    """Return the changed files.

    Args:
        lines: The mark and the path of each change.

    Returns:
        The list of objects.
    """
    return [{"mark": str(mark), "path": path} for mark, path in lines]


def result(
    message: str, hints: tuple[str, ...], check: Json, files: tuple[tuple[Mark, str], ...]
) -> Mapping[str, Json]:
    """Return the result of a command that changes files.

    Args:
        message: The message of the command.
        hints: The hints.
        check: The report of the check, or None.
        files: The changed files.

    Returns:
        The object.
    """
    return {"message": message, "hints": list(hints), "check": check, "changed": changed(files)}
