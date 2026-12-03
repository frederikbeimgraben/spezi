"""Compare two versions of a copy before `update` or `add` replaces it (spec 000085).

The summary lists each new, changed and removed rule. `update` also finds the project rules
that refer to a rule that the new version replaces or removes, and the templates and skills that
a person changed.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import partial
from pathlib import Path

from spezi.checks.check import FOREIGN_REF
from spezi.checks.context import where
from spezi.setup.lock import Locked, read_lock
from spezi.specs.project import IN_FORCE, Project, Spec, Status, hidden, parse_spec
from spezi.specs.refs import INLINE_CODE

type Change = tuple[str, str, str]


def rules_in(
    folder: Path, repo: str, include: tuple[str, ...] = (), own: tuple[str, ...] = ()
) -> Mapping[str, Spec]:
    """Return the rules of a `specs/` folder by their number.

    Args:
        folder: The folder that holds the kind folders.
        repo: The repository of the rules.
        include: The folders below `folder` to read, or empty for all.
        own: The folders below `folder` that a copy leaves out (spec 000048).

    Returns:
        The spec of each number.
    """
    found = sorted(folder.rglob("*.md")) if folder.is_dir() else ()
    files = tuple(
        p
        for p in found
        if p.parent != folder
        and not hidden(p.relative_to(folder))
        and _taken(p.relative_to(folder).as_posix(), include, own)
    )
    parsed = (parse_spec(p, folder, repo) for p in files)
    return {spec.number: spec for spec, errors in parsed if spec and not errors}


def _taken(rel: str, include: tuple[str, ...], own: tuple[str, ...]) -> bool:
    """Tell if a file of a `specs/` folder is in the folders to read.

    Args:
        rel: The path below the `specs/` folder.
        include: The folders to read, or empty for all.
        own: The folders that a copy leaves out.

    Returns:
        True when a folder of `include` holds the file, and no folder of `own`.
    """
    included = not include or any(rel.startswith(f"{f}/") for f in include)
    return included and not any(rel.startswith(f"{o}/") for o in own)


def _rule_changes(old: Mapping[str, Spec], new: Mapping[str, Spec]) -> tuple[Change, ...]:
    """Return each new, changed and removed rule.

    Args:
        old: The rules of the copy now.
        new: The rules of the new version.

    Returns:
        The mark `A`, `M` or `D`, the number and the title of each change, sorted by number.
    """
    added = (("A", n, s.title) for n, s in new.items() if n not in old)
    changed = (
        ("M", n, s.title)
        for n, s in new.items()
        if n in old
        and s.path.read_text(encoding="utf-8") != old[n].path.read_text(encoding="utf-8")
    )
    removed = (("D", n, s.title) for n, s in old.items() if n not in new)
    return tuple(sorted((*added, *changed, *removed), key=lambda c: c[1]))


def _short(commit: str | None) -> str:
    """Return the first 12 characters of a commit, or `-` without a commit.

    Args:
        commit: The commit, or None.

    Returns:
        The short commit.
    """
    return commit[:12] if commit else "-"


def _part(
    repo: str,
    old: tuple[str | None, str | None],
    new: tuple[str | None, str | None],
    via: tuple[str, ...],
    changes: tuple[Change, ...],
) -> str:
    """Return the part of one repository in the summary (spec 000352).

    Args:
        repo: The repository.
        old: The ref and the commit before the command, or None for each value that is not there.
        new: The ref and the commit after the command, or None for each value that is not there.
        via: The direct upstreams of a transitive upstream, or empty for a direct upstream.
        changes: The changed rules.

    Returns:
        The lines of the part.
    """
    tail = f" via {', '.join(via)}" if via else ""
    match old[1] == new[1] and not changes, via:
        case True, _:
            return f"{repo} is up to date at {new[1]}{tail}"
        case False, ():
            head = (
                f"{repo}: {old[0] or '-'} ({_short(old[1])}) -> {new[0] or '-'} ({_short(new[1])})"
            )
        case _:
            head = f"{repo}: {_short(old[1])} -> {_short(new[1])}{tail}"
    body = tuple(f"  {mark} {number} {title}" for mark, number, title in changes)
    return "\n".join((head, *(body or ("  no rule changes",))))


def summary_lines(
    before: Project, after: Project, direct: tuple[str, ...], files: tuple[tuple[str, str], ...]
) -> str:
    """Return the summary of `update` and `add` before `Run?` (spec 000320, 000352, 000353).

    Args:
        before: The project.
        after: The temporary copy of the project after the trial run.
        direct: The direct upstreams of the command, in its order.
        files: The mark and the path of each changed file.

    Returns:
        The text of the summary.
    """
    old_lock = read_lock(before.root)
    new_lock = read_lock(after.root)
    transitive = sorted(
        {r for r, e in old_lock.items() if e.via} | {r for r, e in new_lock.items() if e.via}
    )
    changes = partial(_repo_changes, before, after)
    direct_parts = (
        _part(
            repo, _state(before, old_lock, repo), _state(after, new_lock, repo), (), changes(repo)
        )
        for repo in direct
    )
    commits = {r: ((None, _commit(old_lock, r)), (None, _commit(new_lock, r))) for r in transitive}
    vias = {r: (new_lock.get(r) or old_lock[r]).via for r in transitive}
    transitive_parts = (
        _part(repo, *commits[repo], vias[repo], changes(repo)) for repo in transitive
    )
    parts = (*direct_parts, *transitive_parts)
    copies = f"{after.upstream_dir.relative_to(after.root).as_posix()}/"
    listed = tuple(f"{mark} {path}" for mark, path in files if not path.startswith(copies))
    return "\n".join((*parts, *listed))


def init_summary(
    rows: tuple[tuple[str, str], ...],
    after: Project,
    kit: str,
    files: tuple[tuple[str, str], ...],
) -> str:
    """Return the summary of `init` before `Run?` (spec 000368).

    Args:
        rows: The name and the value of each answer.
        after: The temporary copy of the project after the trial run.
        kit: The repository of the kit.
        files: The mark and the path of each changed file.

    Returns:
        The text of the summary.
    """
    width = max(len(name) for name, _ in rows) + 2
    lock = read_lock(after.root)
    direct = (
        f"{repo}: {after.config.upstream.get(repo) or '-'} ({_short(_commit(lock, repo))}), "
        f"{_count(after, repo)} rules"
        for repo in (kit, *sorted(r for r in after.config.upstream if r != kit))
    )
    transitive = (
        f"{repo}: {_short(entry.commit)}, {_count(after, repo)} rules via {', '.join(entry.via)}"
        for repo, entry in sorted(lock.items())
        if entry.via
    )
    folder = f"{after.upstream_dir.relative_to(after.root).as_posix()}/"
    listed = tuple(f"{mark} {path}" for mark, path in files if not path.startswith(folder))
    settings = tuple(f"  {name.ljust(width)}{value}" for name, value in rows)
    return "\n".join(("Settings:", *settings, "", *direct, *transitive, "", *listed))


def _count(project: Project, repo: str) -> int:
    """Return the number of rules in the copy of one repository.

    Args:
        project: The project.
        repo: The repository.

    Returns:
        The number of rules.
    """
    return len(rules_in(project.upstream_dir / repo, repo))


def _state(
    project: Project, lock: Mapping[str, Locked], repo: str
) -> tuple[str | None, str | None]:
    """Return the ref and the commit of one direct upstream.

    Args:
        project: The project.
        lock: The entries of its `spezi.lock`.
        repo: The repository.

    Returns:
        The ref in `spezi.toml` and the commit in `spezi.lock`, each None when it is not there.
    """
    return project.config.upstream.get(repo), _commit(lock, repo)


def _commit(lock: Mapping[str, Locked], repo: str) -> str | None:
    """Return the commit of one repository in `spezi.lock`, or None without an entry.

    Args:
        lock: The entries of `spezi.lock`.
        repo: The repository.

    Returns:
        The commit or None.
    """
    entry = lock.get(repo)
    return entry.commit if entry is not None else None


def _repo_changes(before: Project, after: Project, repo: str) -> tuple[Change, ...]:
    """Return the changed rules of the copy of one repository.

    Args:
        before: The project.
        after: The temporary copy of the project after the trial run.
        repo: The repository.

    Returns:
        The changed rules.
    """
    return _rule_changes(
        rules_in(before.upstream_dir / repo, repo), rules_in(after.upstream_dir / repo, repo)
    )


def _targets(spec: Spec, repo: str) -> tuple[str, ...]:
    """Return the numbers of the rules of one repository that a spec names.

    Args:
        spec: The spec of the project.
        repo: The repository.

    Returns:
        The numbers from `replaces` and from the references in the text.
    """
    text = INLINE_CODE.sub("", spec.body)
    replaced = (
        entry.partition(":")[2]
        for entry in spec.entries("replaces") or ()
        if entry.startswith(f"{repo}:")
    )
    named = (number for found, number in FOREIGN_REF.findall(text) if found == repo)
    return tuple(dict.fromkeys((*replaced, *named)))


def broken_references(project: Project, repo: str, new: Mapping[str, Spec]) -> tuple[str, ...]:
    """Return each reference of a project rule to a rule that the new version replaces or removes.

    Args:
        project: The project.
        repo: The repository.
        new: The rules of the new version.

    Returns:
        One line for each reference.
    """
    return tuple(
        f"{where(project, spec)}: {repo}:{number} is "
        + (Status.REMOVED if number not in new else (new[number].status or ""))
        for spec in project.load()[0]
        if spec.status in IN_FORCE
        for number in _targets(spec, repo)
        if number not in new or new[number].status not in IN_FORCE
    )
