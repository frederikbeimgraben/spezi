"""The read commands that the command line and the MCP server share."""

from __future__ import annotations

from spezi.check import run, summary
from spezi.errors import SpeziError
from spezi.new import kind_name
from spezi.project import KINDS_BY_PREFIX, SHORT, Project, Spec


class _QueryError(SpeziError):
    """A query names no rule."""


def find(project: Project, ref: str) -> Spec:
    """Return the spec of a short form (spec 000047).

    Args:
        project: The project.
        ref: The ID.

    Returns:
        The spec.

    Raises:
        QueryError: No rule has this ID.
    """
    own = f"{project.config.repo}:" if project.config.repo else None
    local = ref.removeprefix(own) if own and ref.startswith(own) else ref
    spec = project.find(local)
    if spec is None:
        raise _QueryError(_no_rule(project, ref, local))
    return spec


def _no_rule(project: Project, ref: str, local: str) -> str:
    """Return the error for an ID without a rule (spec 000070, 000071).

    Args:
        project: The project.
        ref: The ID as the user gave it.
        local: The ID without the name of the project itself.

    Returns:
        The error. It names a file with the number of the ID that is no readable rule.
    """
    found = SHORT.match(local)
    folder = (
        (project.upstream_dir / found.group(1) if found.group(1) else project.specs_dir)
        if found
        else None
    )
    files = (
        sorted(
            f
            for f in folder.rglob(f"{found.group(2)}_*.md")
            if found.group(1) or project.upstream_dir not in f.parents
        )
        if folder and found and folder.is_dir()
        else []
    )
    return (
        f"{ref!r} names no rule"
        if not files
        else f"{ref!r} names no rule; {files[0].relative_to(project.root).as_posix()} has its"
        " number, but it is no rule that can be read; run spezi check"
    )


def resolve(project: Project, ref: str) -> str:
    """Return the path of a rule, relative to the root of the project (spec 000070).

    Args:
        project: The project.
        ref: The short form.

    Returns:
        The path.
    """
    return path_of(project, find(project, ref))


def path_of(project: Project, spec: Spec) -> str:
    """Return the path of a spec file, relative to the root of the project.

    Args:
        project: The project.
        spec: The spec.

    Returns:
        The path.
    """
    return spec.path.resolve().relative_to(project.root.resolve()).as_posix()


def show(project: Project, ref: str) -> str:
    """Return the full text of a spec.

    Args:
        project: The project.
        ref: The short form.

    Returns:
        The text of the file.
    """
    return find(project, ref).path.read_text(encoding="utf-8")


def _line(spec: Spec) -> str:
    """Return one line of a list: kind letter, short form, status and title.

    Args:
        spec: The spec.

    Returns:
        The line.
    """
    return f"{spec.prefix}\t{spec.short}\t{spec.status}\t{spec.title}"


def rules(project: Project, kind: str | None = None) -> tuple[Spec, ...]:
    """Return the rules of the project and of the copies, optionally of one kind (spec 000072).

    Args:
        project: The project.
        kind: The kind name or the kind letter, or None for all kinds.

    Returns:
        The rules.
    """
    wanted = None if kind is None else kind_name(kind)
    return tuple(
        s for s in project.all_specs() if wanted is None or KINDS_BY_PREFIX.get(s.prefix) == wanted
    )


def listing(project: Project, kind: str | None = None) -> str:
    """Return one line for each rule of the project and of the copies, optionally of one kind.

    Args:
        project: The project.
        kind: The kind name or the kind letter, or None for all kinds.

    Returns:
        The lines.
    """
    return "".join(f"{_line(s)}\n" for s in rules(project, kind))


def matches(project: Project, text: str) -> tuple[Spec, ...]:
    """Return each rule whose title or text holds `text`, without case.

    Args:
        project: The project.
        text: The text to find.

    Returns:
        The rules.
    """
    needle = text.casefold()
    return tuple(
        s
        for s in project.all_specs()
        if needle in s.title.casefold() or needle in s.body.casefold()
    )


def search(project: Project, text: str) -> str:
    """Return one line for each rule whose title or text holds `text`, without case.

    Args:
        project: The project.
        text: The text to find.

    Returns:
        The lines.
    """
    return "".join(f"{_line(s)}\n" for s in matches(project, text))


def check(project: Project, *, write: bool = False) -> tuple[bool, str]:
    """Run the check.

    Args:
        project: The project.
        write: True to write the index and `AGENTS.md` first, as `spezi install` does.

    Returns:
        True without errors, and the report with the errors, the warnings and the counts.
    """
    count, errors, warnings = run(project, write=write)
    return not errors, "".join(f"{e}\n" for e in (*errors, *warnings)) + (
        f"{summary(count, errors, warnings)}\n"
    )
