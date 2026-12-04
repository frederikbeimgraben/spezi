"""`spezi install`: bring a project to the state of its `spezi.toml` and `spezi.lock` (spec 000083).

The command changes no pin. It runs the migrations, loads each copy that does not agree with
`spezi.lock`, writes each missing file of the kit and keeps each file that exists.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from contextlib import ExitStack
from pathlib import Path
from typing import cast

from spezi.changes import MIGRATED, delete_file, remove_tree, write_text
from spezi.checks.agents import AGENTS, BLOCK, CLAUDE, IMPORT, claude_import, marker_error
from spezi.setup.kit import (
    CI_FILES,
    GITLAB_INCLUDE,
    GITLAB_ROOT,
    MCP_NAME,
    check_forge,
    check_program,
    checkout,
    ci_file,
    gitlab_root_text,
    lazy_history,
    own_ref,
    package_data,
    read_mcp,
    skills,
    sync_copies,
    sync_transitive,
    templates,
    write_mcp,
)
from spezi.setup.lock import Locked, read_lock
from spezi.setup.migrations import migrate_project
from spezi.specs.project import (
    ATTRIBUTES_NAME,
    KIT_REPO,
    UPSTREAM_ATTRIBUTE,
    Forge,
    Project,
    kit_rev,
    kit_source,
)
from spezi.specs.refs import for_project, replacements, resolve_replaced


def _files(folder: Path) -> tuple[Path, ...]:
    """Return the files below a folder, relative to it.

    Args:
        folder: The folder.

    Returns:
        The paths, sorted.
    """
    return tuple(
        sorted(p.relative_to(folder) for p in folder.rglob("*") if p.is_file())
        if folder.is_dir()
        else ()
    )


def _missing(source: Path, project: Project) -> tuple[tuple[Path, Path], ...]:
    """Return the template files, and the skill files when `skills` is on, that are missing.

    Args:
        source: The root of the kit.
        project: The project.

    Returns:
        The source file and the target file of each missing file.
    """
    template_pairs = (
        (templates(source) / rel, project.templates_dir / rel) for rel in _files(templates(source))
    )
    skill_pairs = (
        (skill / rel, project.root / ".claude" / "skills" / skill.name / rel)
        for skill in (skills(source) if project.config.on("skills") else ())
        for rel in _files(skill)
    )
    pairs: Iterable[tuple[Path, Path]] = (*template_pairs, *skill_pairs)
    return tuple((src, dst) for src, dst in pairs if not dst.exists())


def _kit_text(project: Project, src: Path, dst: Path) -> str:
    """Return the text of a file of the kit for the project.

    Args:
        project: The project.
        src: The file of the kit.
        dst: The file of the project.

    Returns:
        The text. A skill gets the foreign short form of the rules of the kit (spec 000017).
    """
    text = src.read_text(encoding="utf-8")
    skill = dst.is_relative_to(project.root / ".claude" / "skills") and dst.suffix == ".md"
    return for_project(project.config.upstream, text) if skill else text


KIT_FILES = (
    ".claude/skills/spezi-adopt/SKILL.md",
    ".claude/skills/spezi-approve/SKILL.md",
    ".claude/skills/spezi-check/SKILL.md",
    ".claude/skills/spezi-structure/SKILL.md",
    ".claude/skills/spezi-write/SKILL.md",
    "specs/.templates/TEMPLATE-decision.md",
    "specs/.templates/TEMPLATE-glossary.md",
    "specs/.templates/TEMPLATE-protocol.md",
    "specs/.templates/TEMPLATE-structure.md",
    "specs/.templates/TEMPLATE-term.md",
    "specs/.templates/TEMPLATE.md",
)
"""The templates and the skill files of the kit, for a program that does not hold them.

The package from PyPI and each binary hold no file of the kit (spec 000398). With these names,
such a program finds a missing file without the network (spec 000291).
"""


def _named_missing(project: Project) -> bool:
    """Tell if a template, or a skill file when `skills` is on, of `KIT_FILES` is missing.

    Args:
        project: The project.

    Returns:
        True when one of these files does not exist in the project.
    """
    return any(
        not (project.root / name).exists()
        for name in KIT_FILES
        if project.config.on("skills") or not name.startswith(".claude/")
    )


def _own_source(project: Project, commit: str) -> Path | None:
    """Return the folder of this program when the files of the kit can come from it.

    Args:
        project: The project.
        commit: The commit of the kit in `spezi.lock`.

    Returns:
        The folder of a program that holds the files of the kit, when it is the kit at `commit`
        or when no file is missing. Else None: the files come from the kit repository.
    """
    own = kit_source()
    holds = templates(own).is_dir()
    return own if holds and (kit_rev() == commit or not _missing(own, project)) else None


def _kit_files(project: Project, commit: str) -> None:
    """Write each missing template, and each missing skill, CI file and MCP entry that is on.

    The files come from this program when it holds them and is the kit at `commit`. Else they
    come from a checkout of the kit at `commit`, which the command fetches only when a file is
    missing (spec 000398).

    Args:
        project: The project.
        commit: The commit of the kit in `spezi.lock`.
    """
    forge = project.config.forge
    check_forge(project.root, forge, project.config.on("ci"))
    own = _own_source(project, commit)
    fetch = own is None and (templates(kit_source()).is_dir() or _named_missing(project))
    with ExitStack() as stack:
        source = stack.enter_context(checkout(KIT_REPO, commit)) if fetch else own
        for src, dst in () if source is None else _missing(source, project):
            write_text(dst, _kit_text(project, src, dst))
    job = ci_file(forge, project.config.on("ci"))
    branch = project.config.base_ref.removeprefix("origin/")
    if job is not None and not (project.root / job[1]).exists():
        write_text(
            project.root / job[1],
            package_data(job[0]).replace("{ref}", commit).replace("{branch}", branch),
        )
    root_text = (
        gitlab_root_text(project.root)
        if forge == Forge.GITLAB and project.config.on("ci")
        else None
    )
    if root_text is not None:
        write_text(project.root / GITLAB_ROOT, root_text)
    mcp = project.root / ".mcp.json"
    if project.config.on("mcp") and MCP_NAME not in cast(
        "dict[str, object]", read_mcp(mcp).get("mcpServers", {})
    ):
        write_mcp(project, commit)


def _resolve_skills(project: Project) -> None:
    """Name the project specs in place of each rule that they replace in each skill (spec 000355).

    Only the references change. The remaining text of a skill stays.

    Args:
        project: The project.
    """
    replaced = replacements(project.load()[0])
    for path in (
        sorted(
            p
            for folder in sorted((project.root / ".claude" / "skills").glob("spezi-*"))
            for p in folder.rglob("*.md")
            if p.is_file()
        )
        if replaced and project.config.on("skills")
        else ()
    ):
        text = path.read_text(encoding="utf-8")
        resolved = resolve_replaced(text, replaced)
        if resolved != text:
            write_text(path, resolved)


def _own_parts(project: Project) -> None:
    """Give the kit itself its MCP entry, or remove it when it is off (spec 000083).

    The kit has no entry of itself in `spezi.lock`, so its server runs its own folder.

    Args:
        project: The project of the kit.
    """
    config = project.config
    mcp = project.root / ".mcp.json"
    servers = cast("dict[str, object]", read_mcp(mcp).get("mcpServers", {}))
    match config.on("mcp"), MCP_NAME in servers:
        case True, False:
            write_mcp(project, None)
        case False, True:
            _remove_mcp(mcp)
        case _:
            pass


def _add_attribute(project: Project) -> None:
    """Add the line for the copies to `.gitattributes` when it is missing (spec 000048).

    Args:
        project: The project.
    """
    path = project.root / ATTRIBUTES_NAME
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if project.needs_attribute():
        write_text(
            path,
            "".join(
                (text, "\n" if text and not text.endswith("\n") else "", UPSTREAM_ATTRIBUTE, "\n")
            ),
        )


def _transitive_line(repo: str, new: Locked, old: Locked | None, same: bool) -> tuple[str, ...]:
    """Return the line of one transitive upstream, from its entries of `spezi.lock` (spec 000083).

    Args:
        repo: The repository.
        new: The entry after the command.
        old: The entry before the command, or None.
        same: True to give a line also when the commit did not change.

    Returns:
        The line, or nothing.
    """
    via = ", ".join(new.via)
    match old:
        case None:
            return (f"installed {repo} at {new.commit} via {via}",)
        case Locked(commit=commit) if commit != new.commit:
            return (f"updated {repo} to {new.commit} via {via}",)
        case _ if same:
            return (f"{repo} is up to date at {new.commit} via {via}",)
        case _:
            return ()


def install(project: Project, same: bool = False) -> tuple[str, ...]:
    """Bring a project to the state of `spezi.toml` and `spezi.lock`, without a change of a pin.

    Args:
        project: The project.
        same: True to give the line of each transitive upstream also when its commit did not
            change, for `spezi update` (spec 000067).

    Returns:
        The hints: one line for each transitive upstream that the command installed or
        updated, one line `migrated: <description>` for each migration that ran, and the lines
        to add to an existing `CLAUDE.md`.
    """
    before = read_lock(project.root)
    with lazy_history() as history:
        own = own_ref(project)
        check_program(history, own)
        ran = () if own is None else migrate_project(history, project.root, own)
        fresh = Project.open(project.root)
        copied = (*sync_copies(fresh, history), *sync_transitive(fresh, history))
    _add_attribute(fresh)
    locked = read_lock(fresh.root).get(KIT_REPO)
    config = fresh.config
    if locked is not None:
        _kit_files(fresh, locked.commit)
    _resolve_skills(fresh)
    if config.repo == KIT_REPO:
        _own_parts(fresh)
    transitive = tuple(
        line
        for repo, entry in sorted(read_lock(fresh.root).items())
        if entry.via
        for line in _transitive_line(repo, entry, before.get(repo), same)
    )
    migrated = tuple(f"{MIGRATED}{d}" for d in dict.fromkeys((*ran, *copied)))
    claude = claude_import(fresh.root) if config.on("claude") else ()
    return (*transitive, *migrated, *claude, *(_remove_off(fresh) if locked is not None else ()))


def _remove_file(path: Path, kit_text: str, hint: str) -> tuple[str, ...]:
    """Delete a file that holds only the text of the kit, else give a hint.

    Args:
        path: The file.
        kit_text: The text that the kit writes.
        hint: The hint for a file with a different text.

    Returns:
        The hint, or nothing when the file does not exist or is deleted.
    """
    match path.is_file(), path.is_file() and path.read_text(encoding="utf-8") == kit_text:
        case False, _:
            return ()
        case True, True:
            delete_file(path)
            return ()
        case _:
            return (hint,)


def _remove_mcp(path: Path) -> None:
    """Remove the server `spezi` from `.mcp.json`. Delete the file when nothing stays.

    Args:
        path: The file `.mcp.json`.
    """
    data = read_mcp(path)
    servers = cast("dict[str, object]", data.get("mcpServers", {}))
    if MCP_NAME not in servers:
        return
    rest = {k: v for k, v in servers.items() if k != MCP_NAME}
    kept = (
        {**data, "mcpServers": rest}
        if rest
        else {k: v for k, v in data.items() if k != "mcpServers"}
    )
    match len(kept):
        case 0:
            delete_file(path)
        case _:
            write_text(path, json.dumps(kept, indent=2) + "\n")


def _remove_block(path: Path) -> None:
    """Remove the block of the kit from `AGENTS.md`. Delete the file when nothing stays.

    Args:
        path: The file `AGENTS.md`.
    """
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not BLOCK.search(text) or marker_error(text) is not None:
        return
    rest = BLOCK.sub("", text).strip()
    match rest:
        case "":
            delete_file(path)
        case _:
            write_text(path, f"{rest}\n")


def _remove_gitlab_include(root: Path) -> None:
    """Remove the include of the kit job from `.gitlab-ci.yml`, and `include:` when it is empty.

    Args:
        root: The root of the project.
    """
    path = root / GITLAB_ROOT
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    if GITLAB_INCLUDE not in lines:
        return
    rest = [ln for ln in lines if ln != GITLAB_INCLUDE]
    at = rest.index("include:") if "include:" in rest else -1
    empty = at >= 0 and not (at + 1 < len(rest) and rest[at + 1].startswith("  "))
    kept = "\n".join(ln for i, ln in enumerate(rest) if not (empty and i == at)).strip()
    match kept:
        case "":
            delete_file(path)
        case _:
            write_text(path, f"{kept}\n")


def _remove_off(project: Project) -> tuple[str, ...]:
    """Remove each part of the kit whose switch in `[features]` is off (spec 000084).

    `CLAUDE.md` goes away only when it holds only the text of the kit. Else the command gives a
    hint with what to remove by hand.

    Args:
        project: The project.

    Returns:
        The hints.
    """
    config = project.config
    root = project.root
    if not config.on("skills"):
        for folder in sorted((root / ".claude" / "skills").glob("spezi-*")):
            remove_tree(folder)
        for empty in (root / ".claude" / "skills", root / ".claude"):
            if empty.is_dir() and not any(empty.iterdir()):
                empty.rmdir()
    if not config.on("ci"):
        for _, target in CI_FILES.values():
            delete_file(root / target)
            for folder in (root / target).relative_to(root).parents[:-1]:
                if (root / folder).is_dir() and not any((root / folder).iterdir()):
                    (root / folder).rmdir()
        _remove_gitlab_include(root)
    if not config.on("mcp"):
        _remove_mcp(root / ".mcp.json")
    if not config.on("agents"):
        _remove_block(root / AGENTS)
    return (
        ()
        if config.on("claude")
        else _remove_file(
            root / CLAUDE, f"{IMPORT}\n", f"hint: remove the line {IMPORT} from {CLAUDE}"
        )
    )
