"""Install the kit in a project, and update the copies of different repositories.

`init` replaces the old install script. `update` and `add` replace a copy below
`specs/.upstream/` with the `specs/` folder of its repository at one commit (spec 000048).
"""

from __future__ import annotations

import difflib
import json
import re
import shutil
import subprocess
import tempfile
import tomllib
from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass, field, replace
from enum import StrEnum
from functools import cache, partial
from importlib import resources
from pathlib import Path
from typing import cast

from spezi.changes import recording, remove_tree, replace_tree, undoing, write_text
from spezi.errors import SpeziError
from spezi.setup.known import OTHER_REPO, Known, NoRepoError, no_repo_text, read_known
from spezi.setup.lock import LOCK_NAME, Locked, drop_locked, read_lock, set_locked, tree_hash
from spezi.setup.migrations import History, contains, migrate_copy, migrate_project, pending
from spezi.setup.migrations.m0005_spezi_name import COMMIT as NAME_COMMIT
from spezi.setup.migrations.m0005_spezi_name import OLD_PATHS
from spezi.setup.review import broken_references, rules_in
from spezi.setup.settings import (
    FORGES,
    SettingError,
    Value,
    drop_repo,
    set_keys,
    set_repo,
    write_settings,
)
from spezi.setup.start import start_command
from spezi.setup.transitive import kept, offers, wanted
from spezi.specs.project import (
    CONFIG_NAME,
    FEATURES,
    FOLDER,
    KIT_REPO,
    OLD_KIT_REPO,
    REPO,
    SELF_ERROR,
    TEMPLATES,
    Config,
    Forge,
    Project,
    config_file,
    kit_rev,
    kit_source,
    read_config,
    shown_path,
    user_key,
)
from spezi.specs.refs import for_project, replacements, resolve_replaced
from spezi.ui.ask import Ask, CancelledError, Proposals, StopError
from spezi.ui.spinner import step


class KitError(SpeziError):
    """A command of the kit cannot finish."""


class _MissingRefError(KitError):
    """git finds no such ref in a repository (spec 000379).

    Attributes:
        repo: The repository.
        ref: The ref.
    """

    def __init__(self, repo: str, ref: str) -> None:
        """Keep the repository and the ref.

        Args:
            repo: The repository.
            ref: The ref.
        """
        super().__init__(f"{repo} has no ref {ref!r}")
        self.repo = repo
        self.ref = ref


_NO_REF = ("couldn't find remote ref", "not our ref")
"""The messages of git for a ref that the remote repository does not have."""


def _fetch(tmp: str, repo: str, ref: str, *options: str) -> None:
    """Fetch one ref of a repository into a git folder.

    Args:
        tmp: The git folder.
        repo: The repository.
        ref: The tag, the branch or the commit.
        *options: More options of `git fetch`.

    Raises:
        _MissingRefError: The repository has no such ref.
    """
    try:
        url = f"https://{repo}.git"
        run_command("git", "-C", tmp, "fetch", "-q", *options, "--end-of-options", url, ref)
    except KitError as error:
        if any(m in str(error) for m in _NO_REF):
            raise _MissingRefError(repo, ref) from error
        raise


@contextmanager
def _ref_hint(command: str) -> Generator[None]:
    """Give a missing ref the line of spec 000379, with the command to run again.

    Args:
        command: `add` or `update`.

    Yields:
        Nothing.

    Raises:
        KitError: The block found no ref.
    """
    try:
        yield
    except _MissingRefError as error:
        raise KitError(
            f"{error.repo} has no ref {error.ref!r}; give a tag, a branch or a full commit:"
            f" spezi {command} {error.repo} <ref>"
        ) from error


CI_FILES: Mapping[Forge, tuple[str, str]] = {
    Forge.GITHUB: ("github-workflow.yml", ".github/workflows/spezi.yml"),
    Forge.GITLAB: ("gitlab-ci.yml", ".gitlab/ci/spezi.yml"),
    Forge.CODEBERG: ("codeberg-workflow.yml", ".forgejo/workflows/spezi.yml"),
}
GITLAB_ROOT = ".gitlab-ci.yml"
MCP_NAME = "spezi"
GITLAB_INCLUDE = "  - local: .gitlab/ci/spezi.yml"
VERSION = re.compile(r"^v?[0-9]+(?:\.[0-9]+)*$")


def package_data(name: str) -> str:
    """Return the text of a file of the package data.

    Args:
        name: The file name below `spezi/data/`.

    Returns:
        The text.
    """
    return resources.files("spezi").joinpath("data", name).read_text(encoding="utf-8")


_REMOTE_HOST = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?(?:[^@/]+@)?([^/:]+)")


def run_command(*args: str, cwd: Path | None = None) -> str:
    """Run a command and return its output.

    Args:
        *args: The command and its arguments.
        cwd: The folder to run the command in.

    Returns:
        The output.

    Raises:
        KitError: The command failed.
    """
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        text = str(getattr(error, "stderr", "") or error)
        raise KitError(command_error(args, text)) from error


_NO_REMOTE = re.compile(r"could not resolve host|failed to connect|timed out", re.IGNORECASE)


def command_error(args: tuple[str, ...], text: str) -> str:
    """Return the error of a command that failed.

    Args:
        args: The command and its arguments.
        text: The error output of the command.

    Returns:
        For `git ls-remote` without a network problem: the repository does not exist, or git has
        no access to it. Else the command and its error output.
    """
    url = next((a for a in args if a.startswith("https://")), None)
    match args[:2]:
        case ("git", "ls-remote") if url and not _NO_REMOTE.search(text):
            return (
                f"git cannot read {url}: it does not exist, or git has no access to it;"
                " fix the name, or give git access to it"
            )
        case _:
            return f"{' '.join(args)} failed: {text}"


@contextmanager
def _kit_history() -> Generator[Path]:
    """Fetch the branches and tags of the kit, without file contents, into a temporary folder.

    Yields:
        The folder of the bare clone.
    """
    with tempfile.TemporaryDirectory() as tmp:
        with step(f"reading the history of {KIT_REPO}"):
            run_command("git", "init", "-q", "--bare", tmp)
            run_command(
                "git",
                "-C",
                tmp,
                "fetch",
                "-q",
                "--filter=blob:none",
                "--end-of-options",
                f"https://{KIT_REPO}.git",
                "+refs/heads/*:refs/heads/*",
                "+refs/tags/*:refs/tags/*",
            )
        yield Path(tmp)


@contextmanager
def lazy_history() -> Generator[History]:
    """Give a function that fetches the history of the kit at its first call only.

    Yields:
        The function. It returns the folder of the clone.
    """
    with ExitStack() as stack:
        yield cache(lambda: stack.enter_context(_kit_history()))


def _toml(path: Path) -> Mapping[str, object]:
    """Return the data of a TOML file.

    Args:
        path: The file.

    Returns:
        The data, or an empty mapping for a missing file or no valid TOML.
    """
    try:
        return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except tomllib.TOMLDecodeError:
        return {}


def _table(data: Mapping[str, object], key: str) -> Mapping[str, object]:
    """Return one table of TOML data.

    Args:
        data: The data.
        key: The key of the table.

    Returns:
        The table, or an empty mapping when the key holds no table.
    """
    value = data.get(key)
    return cast("Mapping[str, object]", value) if isinstance(value, dict) else {}


def _upstream_kit_ref(source: Path) -> str | None:
    """Return the kit commit or ref of a checkout of a different repository.

    Args:
        source: The root of the checkout.

    A repository that a kit from before the new name installed has `specs.lock` and
    `specs.toml` with the old name of the kit.

    Returns:
        The commit of the kit in `spezi.lock`, else the kit ref in `spezi.toml`, else None.
    """
    lock = read_lock(source)
    locked = lock.get(KIT_REPO) or lock.get(OLD_KIT_REPO)
    tables = _table(_toml(config_file(source)), "upstream")
    table = _table(tables, KIT_REPO) or _table(tables, OLD_KIT_REPO)
    match locked, table.get("ref"):
        case Locked(commit=commit), _:
            return commit
        case None, str() as ref:
            return ref
        case _:
            return None


def version(name: str) -> tuple[int, ...] | None:
    """Return the numbers of a version tag such as `1.2.3` or `v1.2.3`.

    Args:
        name: The name of the tag.

    Returns:
        The numbers, or None for a name without a version.
    """
    return tuple(int(p) for p in name.removeprefix("v").split(".")) if VERSION.match(name) else None


def _tag_commits(repo: str) -> Mapping[str, str]:
    """Return the commit of each tag of a repository.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.

    Returns:
        The commit of each tag, by the name of the tag. An annotated tag gives its commit.
    """
    with step(f"reading the tags of {repo}"):
        tags = run_command("git", "ls-remote", "--tags", f"https://{repo}.git")
    pairs = (line.split("\t", 1) for line in tags.splitlines() if "\t" in line)
    named = sorted(
        ((ref.removeprefix("refs/tags/"), sha) for sha, ref in pairs),
        key=lambda pair: pair[0].endswith("^{}"),
    )
    return {name.removesuffix("^{}"): sha for name, sha in named}


def _versions(names: Iterable[str]) -> tuple[str, ...]:
    """Return the version tags of the names, the highest version first.

    Args:
        names: The names of the tags.

    Returns:
        The names of the tags with a version.
    """
    return tuple(
        sorted((n for n in names if VERSION.match(n)), key=lambda n: version(n) or (), reverse=True)
    )


def _version_tags(repo: str) -> tuple[str, ...]:
    """Return the version tags of a repository, the highest version first.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.

    Returns:
        The names of the tags.
    """
    return _versions(_tag_commits(repo))


def _head(repo: str) -> tuple[str | None, str | None]:
    """Return the default branch of a repository and its commit.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.

    Returns:
        The name of the branch and the commit, each None when git does not give it.
    """
    with step(f"reading the default branch of {repo}"):
        head = run_command("git", "ls-remote", "--symref", f"https://{repo}.git", "HEAD")
    lines = head.splitlines()
    names = (line.split()[1] for line in lines if line.startswith("ref: "))
    commits = (
        line.split()[0]
        for line in lines
        if line.endswith("\tHEAD") and not line.startswith("ref: ")
    )
    branch = next(names, None)
    return (None if branch is None else branch.removeprefix("refs/heads/"), next(commits, None))


def _default_branch(repo: str) -> str | None:
    """Return the default branch of a repository.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.

    Returns:
        The name of the branch, or None.
    """
    return _head(repo)[0]


def default_ref(repo: str) -> str:
    """Return the tag with the highest version of a repository, else its default branch.

    A tag has a version when it has the form `1.2.3` or `v1.2.3` with one or more numbers.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.

    Returns:
        The tag or the name of the branch.

    Raises:
        KitError: git cannot read the repository, or it has no default branch.
    """
    match _version_tags(repo), _default_branch(repo):
        case (first, *_), _:
            return first
        case (), str() as branch:
            return branch
        case _:
            raise KitError(f"{repo} has no default branch")


OTHER = "other ref..."


def choose_ref(ask: Ask, repo: str, proposal: str) -> str:
    """Ask for the ref of a repository: one of the 10 highest tags, the branch or a typed ref.

    Args:
        ask: The questions.
        repo: The repository.
        proposal: The ref that the question proposes.

    Returns:
        The ref.
    """
    tags = _version_tags(repo)[:10]
    branch = _default_branch(repo)
    choices = (*tags, *((branch,) if branch and branch not in tags else ()), OTHER)
    picked = ask.select(f"Ref of {repo}?", choices, proposal)
    return (
        ask.text(f"Tag, branch or commit of {repo}?", "", lambda t: ref_error(repo, t))
        if picked == OTHER
        else picked
    )


def ref_error(repo: str, ref: str) -> str | None:
    """Return why a typed ref of a repository is not valid, or None (spec 000317).

    Args:
        repo: The repository.
        ref: The typed ref.

    Returns:
        The error, or None for a full commit and for a tag or a branch that the repository has.
    """
    match ref:
        case "":
            return "type a ref"
        case _ if re.fullmatch(r"[0-9a-f]{40}", ref):
            return None
        case _:
            url = f"https://{repo}.git"
            found = run_command("git", "ls-remote", "--tags", "--heads", url, ref).strip()
            return None if found else f"{repo} has no tag or branch {ref!r}; type a full commit"


def _newer_tag(repo: str, ref: str) -> bool:
    """Return True when a repository has a tag with a higher version than `ref`.

    Args:
        repo: The repository.
        ref: The ref of `spezi.toml`.

    Returns:
        False for a ref without a version.
    """
    now = version(ref)
    return now is not None and any((version(t) or ()) > now for t in _version_tags(repo))


@contextmanager
def checkout(repo: str, ref: str) -> Generator[Path]:
    """Check out a repository at one ref into a temporary folder.

    Args:
        repo: The repository as `<host>/<group>/.../<repo>`.
        ref: The tag or the commit.

    Yields:
        The folder of the checkout.
    """
    with tempfile.TemporaryDirectory() as tmp:
        run_command("git", "init", "-q", tmp)
        with step(f"fetching {repo} {ref}"):
            _fetch(tmp, repo, ref, "--depth", "1")
        run_command("git", "-C", tmp, "checkout", "-q", "FETCH_HEAD")
        yield Path(tmp)


def _known_repositories(kit: tuple[Path, str] | None = None) -> tuple[Known, ...]:
    """Read the known repositories from the default branch of the kit (spec 000381).

    Args:
        kit: A checkout of the kit and its commit, or None. When the default branch is at this
            commit, the list comes from this checkout, and the kit is not fetched again.

    Returns:
        The repositories, sorted by name.
    """
    branch, commit = _head(KIT_REPO)
    match kit:
        case (source, at) if at == commit:
            return read_known(source)
        case _:
            with checkout(KIT_REPO, branch or "main") as source:
                return read_known(source)


def _normal_include(include: tuple[str, ...]) -> tuple[str, ...]:
    """Return the folders of `include` without a slash at the ends and without nested ones, sorted.

    Args:
        include: The folders, for example `style/python/`.

    Returns:
        The folders, for example `style/python`.

    Raises:
        KitError: A folder is not a path of kebab-case names.
    """
    stripped = {f.strip("/") for f in include}
    folders = tuple(sorted(f for f in stripped if not any(f.startswith(f"{g}/") for g in stripped)))
    bad = tuple(f for f in folders if not all(FOLDER.match(p) for p in f.split("/")))
    if bad:
        raise KitError(f"include {', '.join(map(repr, bad))} is not a path of kebab-case names")
    return folders


def _own_folders(source: Path, include: tuple[str, ...]) -> tuple[str, ...]:
    """Return the folders of `own` of a repository that its copy leaves out (spec 000048).

    A folder of `own` that `include` names, or that holds a folder of `include`, is copied.

    Args:
        source: The root of a checkout of the repository.
        include: The folders below `specs/` to copy, or empty for all.

    Returns:
        The folders below `specs/`, without slashes at the ends.
    """
    named = tuple(i.strip("/") for i in include)
    return tuple(
        folder
        for folder in (o.strip("/") for o in read_config(source / CONFIG_NAME).own)
        if not any(n == folder or n.startswith(f"{folder}/") for n in named)
    )


def copy_rules(
    source: Path,
    project: Project,
    repo: str,
    include: tuple[str, ...] = (),
    *,
    direct: bool = True,
) -> None:
    """Replace the copy of one repository with its `specs/` folder or the folders of `include`.

    The copy holds `specs/README.md` only without `include` (spec 000048). The copy of a direct
    upstream also holds the `spezi.lock` of the repository (spec 000092).

    Args:
        source: The root of a checkout of the repository.
        project: The project.
        repo: The repository as `<host>/<group>/.../<repo>`.
        include: The folders below `specs/` to copy, or empty for all.
        direct: True for a direct upstream, False for a transitive upstream.

    Raises:
        KitError: The checkout has no `specs/` folder, or a folder of `include`.
    """
    missing = tuple(f for f in include if not (source / "specs" / f).is_dir())
    if not (source / "specs").is_dir():
        raise KitError(f"{repo} has no specs/ folder")
    if missing:
        raise KitError(f"{repo} has no folder specs/{', specs/'.join(missing)}")
    replace_tree(
        source / "specs",
        project.upstream_dir / repo,
        include,
        _own_folders(source, include),
        ((LOCK_NAME, source / LOCK_NAME),) if direct and (source / LOCK_NAME).is_file() else (),
    )


def write_repo(
    project: Project,
    repo: str,
    ref: str,
    include: tuple[str, ...] | None = None,
    transitive: tuple[str, ...] | None = None,
) -> None:
    """Set `ref`, and `include` and `transitive` when given, of one repository in `spezi.toml`.

    The table is added when it is missing. The other lines of `spezi.toml` stay.

    Args:
        project: The project.
        repo: The repository as `<host>/<group>/.../<repo>`.
        ref: The tag, the branch or the commit.
        include: The folders of the copy, empty for all, or None to keep `include` as it is.
        transitive: The transitive upstreams to copy (spec 000092), or None to keep them.

    Raises:
        KitError: The new `spezi.toml` breaks a rule of 000078.
    """
    try:
        write_settings(project.root, lambda doc: set_repo(doc, repo, ref, include, transitive))
    except SettingError as error:
        raise KitError(str(error)) from error


def skills(source: Path) -> tuple[Path, ...]:
    """Return the skill folders of the kit.

    Args:
        source: The root of the kit.

    Returns:
        The folders `.claude/skills/spezi-*`.
    """
    folder = source / ".claude" / "skills"
    return tuple(sorted(p for p in folder.glob("spezi-*") if p.is_dir())) if folder.is_dir() else ()


def _stage_skill(
    skill: Path, staging: Path, project: Project, replaced: Mapping[str, tuple[str, ...]]
) -> Path:
    """Copy a skill of the kit to a staging folder in the form for the project (spec 000017).

    The copy of the project then changes only when the text for the project changes. A rule
    that a project spec replaces gives its place to that spec (spec 000355).

    Args:
        skill: The skill folder of the kit.
        staging: An empty temporary folder.
        project: The project.
        replaced: The project specs that replace each rule of a copy.

    Returns:
        The copy of the skill.
    """
    target = staging / skill.name
    shutil.copytree(skill, target)
    for path in sorted(target.rglob("*.md")):
        path.write_text(
            resolve_replaced(
                for_project(project.config.upstream, path.read_text(encoding="utf-8")), replaced
            ),
            encoding="utf-8",
        )
    return target


def read_mcp(path: Path) -> dict[str, object]:
    """Read `.mcp.json`. A missing file gives an empty object.

    Args:
        path: The file `.mcp.json`.

    Returns:
        The object of the file.

    Raises:
        KitError: The file is no valid JSON, is not an object, or `mcpServers` is not an object.
    """
    try:
        data: object = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except json.JSONDecodeError as error:
        raise KitError(f".mcp.json: no valid JSON: {error}") from error
    match data:
        case dict() if isinstance(cast("dict[str, object]", data).get("mcpServers", {}), dict):
            return cast("dict[str, object]", data)
        case dict():
            raise KitError(".mcp.json: mcpServers is not an object")
        case _:
            raise KitError(".mcp.json: the file is not a JSON object")


def write_mcp(project: Project, ref: str | None) -> None:
    """Write the server `spezi` into `.mcp.json`. Keep the other servers.

    The command starts the program in the way it started (spec 000377).

    Args:
        project: The project.
        ref: The commit of the kit, or None for the kit itself, which runs its own folder
            (spec 000083).
    """
    path = project.root / ".mcp.json"
    data = read_mcp(path)
    servers = cast("dict[str, object]", data.get("mcpServers", {}))
    command = (*start_command(ref), "mcp") if ref else ("nix", "run", ".", "--", "mcp")
    server = {"command": command[0], "args": list(command[1:])}
    write_text(
        path, json.dumps({**data, "mcpServers": {**servers, MCP_NAME: server}}, indent=2) + "\n"
    )


def gitlab_root_text(root: Path) -> str | None:
    """Return the new text of `.gitlab-ci.yml` with the include of the kit job.

    Args:
        root: The root of the project.

    Returns:
        The new text, or None when the file includes the job already.

    Raises:
        KitError: The file has an `include` that is not a block list.
    """
    path = root / GITLAB_ROOT
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    lines = text.splitlines()
    match (
        GITLAB_INCLUDE.strip("- ") in text,
        "include:" in lines,
        any(ln.startswith("include") for ln in lines),
    ):
        case (True, _, _):
            return None
        case (False, True, _):
            at = lines.index("include:") + 1
            return "\n".join((*lines[:at], GITLAB_INCLUDE, *lines[at:])) + "\n"
        case (False, False, True):
            raise KitError(f"{GITLAB_ROOT}: add {GITLAB_INCLUDE.strip()} to include by hand")
        case (False, False, False):
            return f"{text.rstrip()}\n\ninclude:\n{GITLAB_INCLUDE}\n".lstrip()


def ci_file(forge: Forge | None, ci: bool) -> tuple[str, str] | None:
    """Return the data file and the target of the CI job, or None without a CI job (spec 000084).

    Args:
        forge: The forge, or None for no forge.
        ci: The switch `ci` of `[features]`.

    Returns:
        The name of the data file and the path of the CI file, or None.
    """
    return CI_FILES[forge] if ci and forge is not None else None


def check_forge(root: Path, forge: Forge | None, ci: bool) -> None:
    """Fail before a change when the kit cannot write its CI file for a forge.

    With the switch `ci` off, the kit does not read `.gitlab-ci.yml` (spec 000084).

    Args:
        root: The root of the project.
        forge: The forge, or None for no forge.
        ci: The switch `ci` of `[features]`.

    Raises:
        KitError: The forge is unknown, or `.gitlab-ci.yml` cannot get the include.
    """
    if forge is not None and forge not in CI_FILES:
        raise KitError(f"spezi.toml: forge {forge!r} must be github, gitlab or codeberg")
    if forge == Forge.GITLAB and ci:
        gitlab_root_text(root)


def templates(source: Path) -> Path:
    """Return the templates folder of a checkout of the kit, in the new or the old place.

    Args:
        source: The checkout of the kit.

    Returns:
        `specs/.templates/`, or `.specs/templates/` of a kit before the move.
    """
    new = source / "specs" / TEMPLATES
    return new if new.is_dir() else source / ".specs" / "templates"


def _install_kit_files(source: Path, project: Project, ref: str) -> None:
    """Replace the templates, and the skills, the CI file and the MCP server that are on.

    The switches `skills`, `ci` and `mcp` of `[features]` choose the parts (spec 000084).

    Args:
        source: The root of the kit at `ref`.
        project: The project.
        ref: The commit of the kit.

    Raises:
        KitError: The forge in `spezi.toml` is unknown.
    """
    forge = project.config.forge
    check_forge(project.root, forge, project.config.on("ci"))
    job = ci_file(forge, project.config.on("ci"))
    config = project.config
    root_text = (
        gitlab_root_text(project.root) if forge == Forge.GITLAB and config.on("ci") else None
    )
    replace_tree(templates(source), project.templates_dir)
    replaced = replacements(project.load()[0])
    with tempfile.TemporaryDirectory() as staging:
        for skill in skills(source) if config.on("skills") else ():
            replace_tree(
                _stage_skill(skill, Path(staging), project, replaced),
                project.root / ".claude" / "skills" / skill.name,
            )
    branch = config.base_ref.removeprefix("origin/")
    if job is not None:
        write_text(
            project.root / job[1],
            package_data(job[0]).replace("{ref}", ref).replace("{branch}", branch),
        )
    if root_text is not None:
        write_text(project.root / GITLAB_ROOT, root_text)
    if config.on("mcp"):
        _refresh_mcp(project, ref)


def _refresh_mcp(project: Project, ref: str) -> None:
    """Write a missing entry `spezi`, or set the commit of its `nix run` of the kit (spec 000298).

    The other keys of the entry, for example `env`, stay (spec 000298).

    Args:
        project: The project.
        ref: The new commit of the kit.
    """
    path = project.root / ".mcp.json"
    data = read_mcp(path)
    servers = cast("dict[str, object]", data.get("mcpServers", {}))
    entry: object = servers.get(MCP_NAME)
    flake = f"github:{KIT_REPO.split('/', 1)[1]}/"
    args = cast("dict[str, object]", entry).get("args") if isinstance(entry, dict) else None
    words = tuple(str(w) for w in cast("list[object]", args)) if isinstance(args, list) else ()
    command = cast("dict[str, object]", entry).get("command") if isinstance(entry, dict) else None
    match entry is None, command, words:
        case True, _, _:
            write_mcp(project, ref)
        case False, "nix", ("run", str(old), *rest) if old.startswith(flake):
            server = {
                **cast("dict[str, object]", entry),
                "command": "nix",
                "args": ["run", f"{flake}{ref}", *rest],
            }
            if server != entry:
                write_text(
                    path,
                    json.dumps({**data, "mcpServers": {**servers, MCP_NAME: server}}, indent=2)
                    + "\n",
                )
        case _:
            pass


def _detect_forge(root: Path) -> Forge:
    """Return the forge of the host of `git remote origin`.

    Args:
        root: The root of the project.

    Returns:
        `github`, `gitlab` or `codeberg`.

    Raises:
        KitError: The remote names neither GitHub, GitLab nor Codeberg.
    """
    try:
        url = run_command("git", "remote", "get-url", "origin", cwd=root)
    except KitError:
        url = ""
    host = next(iter(_REMOTE_HOST.findall(url)), "").lower()
    match ("gitlab" in host, "github" in host, "codeberg" in host):
        case (True, _, _):
            return Forge.GITLAB
        case (False, True, _):
            return Forge.GITHUB
        case (False, False, True):
            return Forge.CODEBERG
        case (False, False, False):
            raise KitError(
                "cannot find the forge from git remote origin; pass --forge github|gitlab|codeberg"
            )


def _check_repo(repo: str) -> None:
    """Fail for a repository name that is not `<host>/<group>/.../<repo>`.

    Args:
        repo: The repository name.

    Raises:
        KitError: The name has a different form.
    """
    if not re.fullmatch(REPO, repo):
        raise KitError(f"{repo!r} is not <host>/<group>/.../<repo>")


def own_ref(project: Project) -> str | None:
    """Return the kit commit of the project in `spezi.lock`, else the kit ref in `spezi.toml`.

    Args:
        project: The project.

    Before the migration of the name, the kit entry has the old name of the kit.

    Returns:
        The commit or the ref, or None when the project has no kit entry.
    """
    lock = read_lock(project.root)
    refs = (
        ref
        for name in (KIT_REPO, OLD_KIT_REPO)
        for ref in (lock[name].commit if name in lock else None, project.config.upstream.get(name))
        if ref
    )
    return next(refs, None)


def check_program(history: History, own: str | None, *, locked: bool = True) -> None:
    """Fail when this program is an older commit of the kit than the kit of the project.

    Spec 000375.

    Args:
        history: Returns a clone of the kit with its history.
        own: The kit commit or ref of the project, or None.
        locked: True when `own` comes from `spezi.lock`, False for the kit of `spezi init`.

    Raises:
        KitError: The commit of this program is an ancestor of `own` and not the same commit.
    """
    rev = kit_rev()
    if (
        rev
        and own
        and rev != own
        and contains(history(), rev, own)
        and not contains(history(), own, rev)
    ):
        raise KitError(
            f"this program is the kit at {rev}, older than the kit at {own}"
            f"{' in spezi.lock' if locked else ''}; load a newer program"
        )


_UNKNOWN_COMMIT = (
    "hint: this program does not know its kit commit; it can take commits that it cannot read"
)


def _locked_kit(source: Path) -> str | None:
    """Return the kit commit in the `spezi.lock` of a checkout.

    Args:
        source: The root of the checkout.

    Returns:
        The commit, or None when `spezi.lock` names no commit of the kit.
    """
    lock = read_lock(source)
    entry = lock.get(KIT_REPO) or lock.get(OLD_KIT_REPO)
    return entry.commit if entry is not None and entry.commit else None


def _fits(history: History, rev: str, commit: str | None) -> bool:
    """Return True when this program can read a kit commit.

    Args:
        history: Returns a clone of the kit with its history.
        rev: The own commit of this program.
        commit: The kit commit, or None for no commit.

    Returns:
        True for no commit, the own commit or an ancestor of the own commit.
    """
    return commit is None or contains(history(), commit, rev)


def _transitive_fits(repo: str, commit: str, history: History, rev: str) -> bool:
    """Return True when this program can read the kit commit of a transitive upstream.

    Args:
        repo: The transitive upstream.
        commit: Its commit.
        history: Returns a clone of the kit with its history.
        rev: The own commit of this program.

    Returns:
        True when its `spezi.lock` names no kit commit or one that this program can read.
    """
    with checkout(repo, commit) as source:
        return _fits(history, rev, _locked_kit(source))


def _readable(repo: str, history: History, rev: str, commit: str) -> bool:
    """Return True when this program can read one commit of a different repository.

    Spec 000371.

    Args:
        repo: The repository.
        history: Returns a clone of the kit with its history.
        rev: The own commit of this program.
        commit: The commit.

    Returns:
        True when the kit commit of its `spezi.lock` and of each transitive upstream fits.
    """
    with checkout(repo, commit) as source:
        lock = read_lock(source)
        own = _locked_kit(source)
    return _fits(history, rev, own) and all(
        _transitive_fits(name, entry.commit, history, rev)
        for name, entry in sorted(lock.items())
        if name not in (KIT_REPO, OLD_KIT_REPO) and entry.commit
    )


def _history_of(repo: str, ref: str) -> tuple[str, ...]:
    """Return the commits in the history of one ref of a repository, the newest first.

    Args:
        repo: The repository.
        ref: The tag, the branch or the commit.

    Returns:
        The commits.
    """
    with tempfile.TemporaryDirectory() as tmp:
        run_command("git", "init", "-q", "--bare", tmp)
        with step(f"reading the history of {repo} {ref}"):
            _fetch(tmp, repo, ref, "--filter=blob:none")
        return tuple(run_command("git", "-C", tmp, "rev-list", "FETCH_HEAD").split())


def _kit_history_of(history: History, ref: str) -> tuple[str, ...]:
    """Return the commits in the history of one ref of the kit, the newest first.

    Args:
        history: Returns a clone of the kit with its history.
        ref: The tag, the branch or the commit.

    Returns:
        The commits, or none when the clone does not know the ref.
    """
    try:
        return tuple(
            run_command(
                "git", "-C", str(history()), "rev-list", "--end-of-options", f"{ref}^{{commit}}"
            ).split()
        )
    except KitError:
        return ()


def _limited(repo: str, ref: str, history: History, *, given: bool) -> tuple[str, tuple[str, ...]]:
    """Return the newest commit of a ref that this program can read, and the hints.

    Spec 000371, 000372, 000373, 000374.

    Args:
        repo: The repository.
        ref: The tag, the branch or the commit.
        history: Returns a clone of the kit with its history.
        given: True when the command line gives the ref.

    Returns:
        The commit or the ref to fetch, and the hints.

    Raises:
        KitError: The given ref names a commit that this program cannot read, or the ref has
            no commit that this program can read.
    """
    rev = kit_rev()
    if rev is None or not contains(history(), rev, rev):
        return ref, (_UNKNOWN_COMMIT,)
    commits = _kit_history_of(history, ref) if repo == KIT_REPO else _history_of(repo, ref)
    if not commits:
        return ref, ()
    newest = commits[0]
    fits: Callable[[str], bool] = (
        partial(_fits, history, rev) if repo == KIT_REPO else partial(_readable, repo, history, rev)
    )
    if fits(newest):
        return newest, ()
    needs = KitError(f"{repo} at {newest} needs a newer program")
    if given:
        raise needs
    found = next((commit for commit in commits[1:] if fits(commit)), None)
    if found is None:
        raise needs
    return found, (
        f"hint: {repo} has a newer commit {newest}; this program cannot read it,"
        " load a newer program",
    )


@dataclass(frozen=True, slots=True)
class _Plan:
    """What the questions before a copy chose (spec 000085).

    Attributes:
        include: The folders below `specs/` to copy, or empty for all.
        keep: The text of each changed template or skill that stays as it is.
        transitive: The transitive upstreams to copy (spec 000092), or None to keep the list.
        skipped: The transitive upstreams that no question offered and that stay without a copy.
    """

    include: tuple[str, ...]
    keep: Mapping[Path, str] = field(default_factory=dict[Path, str])
    transitive: tuple[str, ...] | None = None
    skipped: tuple[str, ...] = ()


type Review = Callable[[Path, str], _Plan]


def _fetch_copy(
    project: Project,
    repo: str,
    ref: str,
    include: tuple[str, ...],
    history: History,
    own: str | None,
    *,
    kit_files: bool,
    review: Review | None = None,
    direct: bool = True,
    named: tuple[str, ...] = (),
) -> tuple[str, tuple[str, ...], _Plan]:
    """Replace the copy of one repository with its rules at one ref, and migrate the copy.

    Args:
        project: The project.
        repo: The repository as `<host>/<group>/.../<repo>`.
        ref: The tag, the branch or the commit to fetch.
        include: The folders below `specs/` to copy, or empty for all.
        history: Returns a clone of the kit with its history.
        own: The kit commit or ref of the project, or None.
        kit_files: True to also replace the templates, the skills, the CI file and the MCP
            server entry from the kit.
        review: Asks the questions before the copy, with the checkout and its commit, or None.
        direct: True for a direct upstream, False for a transitive upstream (spec 000092).
        named: Each folder of `--include` as the user gave it, also inside a different folder
            of `include` (spec 000307).

    Returns:
        The commit of the copy, the descriptions of the migrations of the copy that ran, and
        the plan of the questions.

    Raises:
        KitError: The kit is too old, the repository uses a newer kit than the project, or a
            folder of `named` does not exist.
    """
    with checkout(repo, ref) as source:
        commit = run_command("git", "-C", str(source), "rev-parse", "HEAD").strip()
        if repo == KIT_REPO and not templates(source).is_dir():
            raise KitError(f"the kit at {commit} has no templates; it is too old")
        if repo == KIT_REPO:
            check_forge(project.root, project.config.forge, project.config.on("ci"))
        missing = tuple(f for f in named if not (source / "specs" / f).is_dir())
        if missing:
            raise KitError(f"{repo} has no folder specs/{', specs/'.join(missing)}")
        theirs = None if repo == KIT_REPO else _upstream_kit_ref(source)
        if theirs and own and theirs != own and not contains(history(), theirs, own):
            raise KitError(
                f"{repo} at {commit} needs the kit at {theirs} or later; run spezi update first"
            )
        plan = review(source, commit) if review else _Plan(include)
        copy_rules(source, project, repo, plan.include, direct=direct)
        ran = migrate_copy(
            history, project.upstream_dir / repo, commit if repo == KIT_REPO else theirs
        )
        if kit_files:
            _install_kit_files(source, project, commit)
        for path, text in plan.keep.items():
            write_text(path, text)
    return commit, ran, plan


def _lock(project: Project, repo: str, ref: str, commit: str, include: tuple[str, ...]) -> None:
    """Write the entry of one repository to `spezi.lock` with the hash of its copy.

    Args:
        project: The project.
        repo: The repository.
        ref: The ref of `spezi.toml`.
        commit: The commit of the copy.
        include: The folders of the copy, without slashes.
    """
    set_locked(
        project.root, repo, Locked(ref, commit, include, tree_hash(project.upstream_dir / repo))
    )


def _stale_copies(project: Project) -> tuple[str, ...]:
    """Return the repositories whose copy does not agree with `spezi.lock` and `spezi.toml`.

    Args:
        project: The project.

    Returns:
        The repositories, sorted.
    """
    lock = read_lock(project.root)
    return tuple(
        repo
        for repo, ref in sorted(project.config.upstream.items())
        if ref is not None and not _copy_agrees(project, repo, ref, lock.get(repo))
    )


def _copy_agrees(project: Project, repo: str, ref: str, entry: Locked | None) -> bool:
    """Tell if the copy of one repository agrees with its entry of `spezi.lock` and `spezi.toml`.

    Args:
        project: The project.
        repo: The repository.
        ref: Its `ref` in `spezi.toml`.
        entry: Its entry in `spezi.lock`, or None.

    Returns:
        True when the entry has the ref, the folders and the hash of the copy.
    """
    include = _normal_include(project.config.include.get(repo, ()))
    return (
        entry is not None
        and (entry.ref, entry.include) == (ref, include)
        and entry.hash == tree_hash(project.upstream_dir / repo)
    )


def sync_copies(project: Project, history: History) -> tuple[str, ...]:
    """Load each copy again that does not agree with `spezi.lock` and `spezi.toml` (spec 000083).

    A copy whose `ref` in `spezi.toml` did not change comes from its commit in `spezi.lock`.
    Else the command resolves `ref` again.

    Args:
        project: The project.
        history: Returns a clone of the kit with its history.

    Returns:
        The descriptions of the migrations of the copies that ran.
    """
    lock = read_lock(project.root)
    own = own_ref(project)
    return tuple(
        dict.fromkeys(
            d
            for repo in _stale_copies(project)
            for d in _sync_copy(project, repo, lock.get(repo), history, own)
        )
    )


def _sync_copy(
    project: Project, repo: str, entry: Locked | None, history: History, own: str | None
) -> tuple[str, ...]:
    """Load the copy of one repository again and write its commit to `spezi.lock`.

    Args:
        project: The project.
        repo: The repository.
        entry: The entry of the repository in `spezi.lock` before the command, or None.
        history: Returns a clone of the kit with its history.
        own: The kit commit of the project, or None.

    Returns:
        The descriptions of the migrations of the copy that ran.
    """
    ref = project.config.upstream[repo] or ""
    include = _normal_include(project.config.include.get(repo, ()))
    fetch = entry.commit if entry is not None and entry.ref == ref else ref
    commit, done, _ = _fetch_copy(project, repo, fetch, include, history, own, kit_files=False)
    _lock(project, repo, ref, commit, include)
    return done


def _drop_copy(project: Project, repo: str) -> None:
    """Remove the copy of one repository and each empty folder above it.

    Args:
        project: The project.
        repo: The repository.
    """
    remove_tree(project.upstream_dir / repo)
    for parent in (project.upstream_dir / repo).parents:
        if parent == project.upstream_dir or not parent.is_dir() or any(parent.iterdir()):
            break
        parent.rmdir()


def sync_transitive(project: Project, history: History) -> tuple[str, ...]:
    """Load each copy of a transitive upstream again that does not agree with `spezi.lock`.

    The commit and the folders come from the `spezi.lock` in the copy of each direct upstream.
    A copy and an entry of `spezi.lock` that no table and no list `transitive` names go
    (spec 000083, 000092). A repository with a conflict keeps its copy; the check shows the error.

    Args:
        project: The project.
        history: Returns a clone of the kit with its history.

    Returns:
        The descriptions of the migrations of the copies that ran.
    """
    lock = read_lock(project.root)
    own = own_ref(project)
    same = {
        name: entry
        for name, want in wanted(project).items()
        if (entry := lock.get(name)) is not None
        and (entry.commit, entry.include) == (want.commit, want.include)
        and entry.hash == tree_hash(project.upstream_dir / name)
    }
    for name, want in sorted(wanted(project).items()):
        if name in same and same[name].via != want.via:
            set_locked(project.root, name, replace(same[name], via=want.via))
    stale = tuple(
        (name, want) for name, want in sorted(wanted(project).items()) if name not in same
    )
    ran = tuple(
        d
        for name, want in stale
        for d in _fetch_transitive(project, name, want.commit, want.include, want.via, history, own)
    )
    stay = kept(project)
    for repo in sorted(project.copies() - stay):
        _drop_copy(project, repo)
    drop_locked(project.root, stay)
    return tuple(dict.fromkeys(ran))


def _fetch_transitive(
    project: Project,
    repo: str,
    commit: str,
    include: tuple[str, ...],
    via: tuple[str, ...],
    history: History,
    own: str | None,
) -> tuple[str, ...]:
    """Replace the copy of one transitive upstream and write its entry to `spezi.lock`.

    Args:
        project: The project.
        repo: The repository.
        commit: The commit of the copy.
        include: The folders of the copy, empty for all.
        via: The direct upstreams that bring it.
        history: Returns a clone of the kit with its history.
        own: The kit commit or ref of the project, or None.

    Returns:
        The descriptions of the migrations of the copy that ran.
    """
    got, ran, _ = _fetch_copy(
        project, repo, commit, include, history, own, kit_files=False, direct=False
    )
    set_locked(
        project.root,
        repo,
        Locked("", got, include, tree_hash(project.upstream_dir / repo), via),
    )
    return ran


def _ask_transitive(
    ask: Ask, direct: str, offered: tuple[str, ...], recursive: bool
) -> tuple[str, ...]:
    """Ask which transitive upstreams of a direct upstream to copy (spec 000085).

    Args:
        ask: The questions.
        direct: The direct upstream.
        offered: The repositories that its copy can bring.
        recursive: True for `-r`: each one without a question.

    Returns:
        The chosen repositories, sorted. Without a terminal and without `-r`, none.
    """
    match recursive, bool(offered) and ask.interactive:
        case True, _:
            return tuple(sorted(offered))
        case False, True:
            return tuple(
                sorted(
                    ask.checkbox(
                        f"Transitive upstreams of {direct} to copy?",
                        tuple((r, False) for r in offered),
                    )
                )
            )
        case _:
            return ()


def tracked(root: Path) -> tuple[str, ...]:
    """Return the files that git tracks in a project.

    Args:
        root: The root of the project.

    Returns:
        The paths relative to the root, as they are also with other than ASCII letters, or
        nothing outside a git repository.
    """
    try:
        return tuple(f for f in run_command("git", "ls-files", "-z", cwd=root).split("\0") if f)
    except KitError:
        return ()


def _remote_base(root: Path) -> str:
    """Return the default branch of `origin`, as git knows it, else `origin/main`.

    Args:
        root: The root of the project.

    Returns:
        The branch, for example `origin/develop`.
    """
    try:
        found = run_command(
            "git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=root
        ).strip()
    except KitError:
        found = ""
    return found or "origin/main"


def code_dir_choices(
    files: tuple[str, ...], suffixes: frozenset[str]
) -> tuple[tuple[str, bool], ...]:
    """Return the folders for `code_dirs`, checked when they hold a file of `suffixes`.

    Args:
        files: The tracked files.
        suffixes: The file types of the code.

    Returns:
        Each top folder that is not hidden and not `specs`, and True when it holds code.
    """
    tops = sorted({f.split("/")[0] for f in files if "/" in f} - {"specs"})
    return tuple(
        (
            top,
            any(f.startswith(f"{top}/") and Path(f).suffix in suffixes for f in files),
        )
        for top in tops
        if not top.startswith(".")
    )


def suffix_choices(
    files: tuple[str, ...], dirs: tuple[str, ...], default: frozenset[str]
) -> tuple[tuple[str, bool], ...]:
    """Return the file types for `code_suffixes`, checked when a file of `dirs` has them.

    Args:
        files: The tracked files.
        dirs: The folders with code.
        default: The default file types.

    Returns:
        The default file types and the types in `dirs`, each with True when `dirs` has it.
    """
    found = {
        Path(f).suffix for f in files if Path(f).suffix and any(f.startswith(f"{d}/") for d in dirs)
    }
    return tuple((s, s in found) for s in sorted(default | found))


def features_answer(
    ask: Ask, offered: tuple[str, ...] = FEATURES, on: tuple[str, ...] | None = None
) -> tuple[str, ...]:
    """Ask for the parts of the kit until `claude` comes only with `agents` (spec 000084, 000316).

    Args:
        ask: The questions.
        offered: The parts to choose from.
        on: The parts of the last answer, or None for each part on.

    Returns:
        The parts that are on.
    """
    picked = ask.checkbox("Parts of the kit?", tuple((f, on is None or f in on) for f in offered))
    if "claude" in picked and "agents" not in picked:
        ask.show("claude needs agents: CLAUDE.md imports AGENTS.md")
        return features_answer(ask, offered, picked)
    return picked


def _subfolder_warning(root: Path) -> tuple[str, ...]:
    """Return the warning for a project below the root of its git repository (spec 000397).

    Args:
        root: The root of the project.

    Returns:
        The warning, or nothing at the root of the git repository or outside git.
    """
    try:
        top = Path(run_command("git", "rev-parse", "--show-toplevel", cwd=root).strip()).resolve()
    except KitError:
        return ()
    here = root.resolve()
    return (
        ()
        if top == here
        else (
            f"warning: {here} is not the root of the git repository {top}; features.ci is off,"
            " because the forge runs only the CI files in the root",
        )
    )


@dataclass(frozen=True, slots=True)
class Start:
    """The answers of the questions of `init` (spec 000085).

    Attributes:
        forge: The forge, or None for no forge (spec 000316).
        base_ref: The base branch.
        code_dirs: The folders with code.
        code_suffixes: The file types of the code.
        features: The parts of the kit that are on.
        owner: The login to write to `git config --local` (spec 000316), or empty.
        repo: The full name of the project, or empty (spec 000092).
        added: The known repositories to add (spec 000316).
        lines: The files that get their missing line (spec 000363).
    """

    forge: Forge | None
    base_ref: str
    code_dirs: tuple[str, ...]
    code_suffixes: tuple[str, ...]
    features: tuple[str, ...]
    owner: str
    repo: str = ""
    added: tuple[Known, ...] = ()
    lines: tuple[str, ...] = ()


def _owner_known(root: Path, forge: Forge | None) -> bool:
    """Return True when git knows the login of the user (spec 000316).

    Args:
        root: The root of the project.
        forge: The forge, or None for no forge.

    Returns:
        True when `git config <forge>.user`, or `spezi.user` without a forge, has a value.
    """
    try:
        return bool(run_command("git", "config", user_key(forge), cwd=root).strip())
    except KitError:
        return False


def remote_repo(root: Path) -> str:
    """Return the full name of the project from the URL of `git remote origin`.

    A port of the URL does not count, and the host is in lower case.

    Args:
        root: The root of the project.

    Returns:
        `<host>/<group>/.../<repo>`, or empty when there is no such remote.
    """
    try:
        url = run_command("git", "remote", "get-url", "origin", cwd=root).strip()
    except KitError:
        return ""
    found = re.fullmatch(
        r"[A-Za-z+]+://(?:[^@/]+@)?([^/:]+)(?::[0-9]+)?/(.+?)(?:\.git)?/?", url
    ) or re.fullmatch(r"(?:[^@/]+@)?([^/:]+):(.+?)(?:\.git)?/?", url)
    name = f"{found.group(1).lower()}/{found.group(2)}" if found else ""
    return name if re.fullmatch(REPO, name) else ""


def _repo_answer(text: str) -> str | None:
    """Return why a text is no full name of a repository, or None.

    Args:
        text: The answer.

    Returns:
        The error, or None for an empty text or a valid name.
    """
    return None if not text or re.fullmatch(REPO, text) else "type <host>/<group>/.../<repo>"


def _ask_start(
    root: Path,
    forge: Forge | None,
    ask: Ask,
    known: tuple[Known, ...] = (),
    warnings: tuple[str, ...] = (),
) -> Start:
    """Ask the questions of `init`, or take their proposals (spec 000085, 000316).

    Args:
        root: The root of the project.
        forge: The forge of `--forge`, or None.
        ask: The questions.
        known: The known repositories (spec 000381).
        warnings: The warning for a project below the root of its git repository, which turns
            `ci` off (spec 000397).

    Returns:
        The answers.

    Raises:
        KitError: The forge is unknown without a terminal.
    """
    for warning in warnings:
        ask.show(warning)
    features = features_answer(ask, tuple(f for f in FEATURES if not (warnings and f == "ci")))
    found = forge or (_forge_answer(root, ask) if "ci" in features else None)
    base = ask.text(
        "Base branch (base_ref)?", _remote_base(root), lambda t: None if t else "type a branch"
    )
    files = tracked(root)
    default = Config().code_suffixes
    dir_choices = code_dir_choices(files, default)
    dirs = ask.checkbox("Folders with code (code_dirs)?", dir_choices) if dir_choices else ()
    suffixes = (
        ask.checkbox(
            "File types of the code (code_suffixes)?", suffix_choices(files, dirs, default)
        )
        if dirs
        else tuple(sorted(default))
    )
    repo = ask.text(
        "Full name of this project (repo, empty: none)?", remote_repo(root), _repo_answer
    ).strip()
    labels = {k.label: k for k in known if k.repo not in (repo, KIT_REPO)}
    added = (
        tuple(
            labels[c]
            for c in ask.checkbox("Repositories to add?", tuple((c, False) for c in labels))
        )
        if labels
        else ()
    )
    place = "" if found is None else f" on {found}"
    owner = (
        ""
        if _owner_known(root, found)
        else ask.text(f"Your login{place}, the owner of new specs (empty: none)?", "")
    )
    return Start(
        found,
        base,
        dirs,
        suffixes,
        features,
        owner.strip(),
        repo,
        added,
        _ask_lines(root, features, ask),
    )


def _forge_answer(root: Path, ask: Ask) -> Forge:
    """Ask for the forge, with the forge of `git remote origin` as proposal (spec 000287).

    Args:
        root: The root of the project.
        ask: The questions.

    Returns:
        The forge.

    Raises:
        KitError: The forge is unknown without a terminal.
    """
    detected = detected_forge(root)
    if detected is None and not ask.interactive:
        _detect_forge(root)
    return Forge(ask.select("Forge?", FORGES, detected))


def detected_forge(root: Path) -> Forge | None:
    """Return the forge of the host of `git remote origin`, or None (spec 000287).

    Args:
        root: The root of the project.

    Returns:
        `github`, `gitlab`, `codeberg`, or None for an unknown host.
    """
    try:
        return _detect_forge(root)
    except KitError:
        return None


def answer_rows(start: Start) -> tuple[tuple[str, str], ...]:
    """Return the name and the value of each answer of `init` for the summary (spec 000368).

    Args:
        start: The answers.

    Returns:
        The rows.
    """
    off = tuple(f for f in FEATURES if f not in start.features)
    features = ", ".join(start.features) + (f" (off: {', '.join(off)})" if off else "")
    login = f"{start.owner} (git config --local {user_key(start.forge)})"
    settings = (
        ("forge", start.forge or "-"),
        ("base_ref", start.base_ref),
        ("code_dirs", ", ".join(start.code_dirs) or "-"),
        ("code_suffixes", ", ".join(start.code_suffixes) or "-"),
        ("repo", start.repo or "-"),
    )
    repositories = ("repositories", ", ".join(k.repo for k in start.added) or "-")
    lines = tuple(("line", f"{_LINE[name][0]} to {name}") for name in start.lines)
    logins = (("login", login),) if start.owner else ()
    return (*settings, repositories, ("features", features), *logins, *lines)


def _write_start(root: Path, start: Start) -> None:
    """Write the answers of `init` to `spezi.toml`.

    Args:
        root: The root of the project.
        start: The answers.
    """
    values: tuple[tuple[str, Value], ...] = (
        *((("forge", start.forge),) if start.forge is not None else ()),
        ("base_ref", start.base_ref),
        ("code_dirs", start.code_dirs),
        ("code_suffixes", start.code_suffixes),
        *((("repo", start.repo),) if start.repo else ()),
        *((f"features.{f}", f in start.features) for f in FEATURES),
    )
    write_settings(root, lambda doc: set_keys(doc, values))


def set_owner(root: Path, start: Start) -> None:
    """Write the login of the answers to `git config --local` (spec 000316).

    Args:
        root: The root of the project.
        start: The answers.
    """
    if start.owner:
        with suppress(KitError):
            run_command("git", "config", "--local", user_key(start.forge), start.owner, cwd=root)


def _kept(root: Path, source: Path, start: Start) -> tuple[str, ...]:
    """Return the hint for each file of the kit that exists before `init` (spec 000360).

    Args:
        root: The root of the project.
        source: The root of the kit.
        start: The answers of the questions.

    Returns:
        The line `hint: <path> exists; spezi init keeps it` for each such file.
    """
    template_files = (
        f"specs/{TEMPLATES}/{p.relative_to(templates(source)).as_posix()}"
        for p in sorted(templates(source).rglob("*"))
        if p.is_file()
    )
    skill_files = (
        f".claude/skills/{skill.name}/{p.relative_to(skill).as_posix()}"
        for skill in (skills(source) if "skills" in start.features else ())
        for p in sorted(skill.rglob("*"))
        if p.is_file()
    )
    job = ci_file(start.forge, "ci" in start.features)
    files = (*template_files, *skill_files, *(() if job is None else (job[1],)))
    servers = cast("dict[str, object]", read_mcp(root / ".mcp.json").get("mcpServers", {}))
    mcp = (".mcp.json",) if "mcp" in start.features and MCP_NAME in servers else ()
    return tuple(
        f"hint: {rel} exists; spezi init keeps it"
        for rel in (*(f for f in files if (root / f).exists()), *mcp)
    )


@dataclass(frozen=True, slots=True)
class InitPlan:
    """The answers of `init` and the checkout of the kit (spec 000066).

    Attributes:
        source: The checkout of the kit.
        ref: The ref of the kit.
        commit: The commit of the kit.
        start: The answers.
        kept: The warning for a folder below the root of git (spec 000397), and the hint for
            each file of the kit that exists before `init` (spec 000360).
    """

    source: Path
    ref: str
    commit: str
    start: Start
    kept: tuple[str, ...]


@contextmanager
def planned_init(root: Path, forge: Forge | None, ask: Ask | None = None) -> Generator[InitPlan]:
    """Check the project, check out the kit (spec 000066) and ask the questions of `init`.

    Args:
        root: The root of the project.
        forge: `github`, `gitlab`, `codeberg`, or None to ask or to read `git remote origin`.
        ask: The questions, or None to take the proposals.

    Yields:
        The plan, while the checkout of the kit exists.

    Raises:
        KitError: The project has the kit already, is the kit, or is no folder.
    """
    if not root.is_dir():
        raise KitError(
            f"{shown_path(str(root))} is no folder; fix the path, or make the folder first"
        )
    if root.resolve() == kit_source().resolve():
        raise KitError("the project must not be the kit itself")
    if config_file(root).exists():
        raise KitError(f"{config_file(root).name} exists; run spezi install or spezi update")
    with lazy_history() as history:
        ref, at = _init_kit(history)
        with checkout(KIT_REPO, at) as source:
            yield from _init_plan(root, forge, ask, history, (source, ref))


def _init_kit(history: History) -> tuple[str, str]:
    """Return the `ref` of the kit for `init` and the commit or ref to check out (spec 000066).

    Args:
        history: Returns a clone of the kit with its history.

    Returns:
        The `ref` for `spezi.toml`, and the own commit or the `ref`.

    Raises:
        KitError: The kit has no default branch.
    """
    own = kit_rev()
    match own if own is not None and contains(history(), own, own) else None:
        case str() as commit:
            tags = _tag_commits(KIT_REPO)
            named = _versions(n for n, c in tags.items() if c == commit)
            return (named[0] if named else _branch_of_kit(), commit)
        case None:
            ref = default_ref(KIT_REPO)
            return ref, ref


def _branch_of_kit() -> str:
    """Return the default branch of the kit.

    Returns:
        The name of the branch.

    Raises:
        KitError: The kit has no default branch.
    """
    match _default_branch(KIT_REPO):
        case str() as branch:
            return branch
        case None:
            raise KitError(f"{KIT_REPO} has no default branch")


def _init_plan(
    root: Path, forge: Forge | None, ask: Ask | None, history: History, kit: tuple[Path, str]
) -> Generator[InitPlan]:
    """Check the checkout of the kit and ask the questions of `init`.

    Args:
        root: The root of the project.
        forge: `github`, `gitlab`, `codeberg`, or None to ask or to read `git remote origin`.
        ask: The questions, or None to take the proposals.
        history: Returns a clone of the kit with its history.
        kit: The checkout of the kit and the `ref` for `spezi.toml`.

    Yields:
        The plan.

    Raises:
        KitError: The program is older than the kit, or the kit has no templates.
    """
    source, ref = kit
    commit = run_command("git", "-C", str(source), "rev-parse", "HEAD").strip()
    check_program(history, commit, locked=False)
    if not templates(source).is_dir():
        raise KitError(f"the kit at {commit} has no templates; it is too old")
    warnings = _subfolder_warning(root)
    start = _ask_start(
        root, forge, ask or Proposals(), _known_repositories((source, commit)), warnings
    )
    check_forge(root, start.forge, "ci" in start.features)
    yield InitPlan(source, ref, commit, start, (*warnings, *_kept(root, source, start)))


def write_init(root: Path, plan: InitPlan) -> Project:
    """Write `spezi.toml` and the lines of the answers, and copy the kit (spec 000066).

    The files of the kit come with `spezi install`, which writes only the missing files
    (spec 000360). The kit gets no transitive upstream (spec 000066).

    Args:
        root: The root of the project, or of its trial copy (spec 000367).
        plan: The plan of `init`.

    Returns:
        The project.
    """
    start = plan.start
    template = package_data(CONFIG_NAME)
    write_text(
        root / CONFIG_NAME,
        template.replace('forge = "{forge}"\n', "")
        if start.forge is None
        else template.replace("{forge}", start.forge),
    )
    _write_start(root, start)
    _add_lines(root, start.lines)
    (root / "specs").mkdir(exist_ok=True)
    project = Project.open(root)
    copy_rules(plan.source, project, KIT_REPO)
    write_repo(project, KIT_REPO, plan.ref, None, None)
    _lock(project, KIT_REPO, plan.ref, plan.commit, ())
    return Project.open(root)


_LINE: Mapping[str, tuple[str, str]] = {
    "CLAUDE.md": ("@AGENTS.md", "claude"),
}
"""The line that `init` offers to add to a file that exists, and its switch (spec 000085)."""


def _ask_lines(root: Path, features: tuple[str, ...], ask: Ask) -> tuple[str, ...]:
    """Ask to add the missing line to a `CLAUDE.md` that exists (spec 000363).

    Args:
        root: The root of the project.
        features: The switches that are on.
        ask: The questions.

    Returns:
        The files that get their line.
    """
    return tuple(
        name
        for name, (line, switch) in _LINE.items()
        if switch in features
        and (root / name).is_file()
        and line not in (root / name).read_text(encoding="utf-8").splitlines()
        and ask.confirm(f"Add the line {line} to {name}?", False)
    )


def _add_lines(root: Path, names: tuple[str, ...]) -> None:
    """Add the missing line to each file of a list.

    Args:
        root: The root of the project.
        names: The files.
    """
    for name in names:
        text = (root / name).read_text(encoding="utf-8")
        line = _LINE[name][0]
        write_text(root / name, f"{text.rstrip()}\n{line}\n" if text.strip() else f"{line}\n")


def _repo_name(repo: str) -> str:
    """Return the full name of a repository, with `kit` for the kit and without `.git` (000304).

    Args:
        repo: The name, or `kit`.

    Returns:
        The full name.
    """
    return KIT_REPO if repo == "kit" else repo.removesuffix(".git")


def _two_levels(folder: Path) -> tuple[str, ...]:
    """Return the kind folders of a `specs/` folder and their direct folders.

    Args:
        folder: The `specs/` folder of a checkout.

    Returns:
        The paths, for example `style` and `style/python`, sorted.
    """
    return tuple(
        sorted(
            p.relative_to(folder).as_posix()
            for p in (*folder.glob("*"), *folder.glob("*/*"))
            if p.is_dir() and not any(part.startswith(".") for part in p.relative_to(folder).parts)
        )
    )


def _inside(folder: str, names: tuple[str, ...]) -> bool:
    """Return True when a name of `names` is the folder or a folder above it.

    Args:
        folder: The folder below `specs/`.
        names: The folders, without slashes at the ends.

    Returns:
        True when a name holds the folder.
    """
    return any(folder == n or folder.startswith(f"{n}/") for n in names)


def folder_choices(
    source: Path, now: tuple[str, ...]
) -> tuple[tuple[tuple[str, bool], ...], frozenset[str]]:
    """Return the checklist of the folders of a checkout (spec 000361).

    Args:
        source: The root of the checkout.
        now: The folders of `include` now, or empty for all.

    Returns:
        The folders with their ticks, and the folders that are not in `own`.
    """
    own = tuple(o.strip("/") for o in read_config(source / CONFIG_NAME).own)
    folders = _two_levels(source / "specs")
    plain = frozenset(f for f in folders if not _inside(f, own))
    named = tuple(n.strip("/") for n in now)
    return tuple((f, _inside(f, named) if named else f in plain) for f in folders), plain


def chosen_include(picked: tuple[str, ...], plain: frozenset[str]) -> tuple[str, ...]:
    """Return `include` for the ticked folders: empty when they are the folders not in `own`.

    Args:
        picked: The ticked folders.
        plain: The folders that are not in `own`.

    Returns:
        The folders of `include`, or empty for all.
    """
    return () if frozenset(picked) == plain else _normal_include(picked)


def _covered(path: str, include: tuple[str, ...]) -> bool:
    """Return True when a folder of `include` holds `path` or is below it.

    Args:
        path: The folder below `specs/`.
        include: The folders of the copy.

    Returns:
        True when the copy holds the folder.
    """
    return any(path == f or path.startswith(f"{f}/") or f.startswith(f"{path}/") for f in include)


def _changed_kit_files(
    project: Project, source: Path, old: str, history: History
) -> Mapping[Path, tuple[str, str]]:
    """Return each template and skill that a person changed, with its text and its new text.

    A file is changed when it is not the same as in the kit at `old`, also after the migrations
    of the project, and not the same as in the new kit (spec 000318).

    Args:
        project: The project.
        source: The checkout of the new kit.
        old: The commit of the kit in `spezi.lock`.
        history: Returns a clone of the kit with its history.

    Returns:
        The local text and the text of the new kit of each changed file.
    """
    pairs = (*_template_pairs(project, source), *_skill_pairs(project, source))
    replaced = replacements(project.load()[0])
    differs = tuple(
        (local, new, bases, rel)
        for local, new, bases, rel in pairs
        if local.read_text(encoding="utf-8") != _new_form(project, local, new, replaced)
    )
    if not differs:
        return {}
    with checkout(KIT_REPO, old) as before:
        old_files = (
            (local, before / base / rel)
            for local, _, bases, rel in differs
            for base in (*bases, *(name for b in bases for name in _old_names(b)))
        )
        olds = {
            local: _project_form(project, local, path.read_text(encoding="utf-8"), replaced)
            for local, path in old_files
            if path.is_file()
        }
        migrated = _migrated(project, history, old, before, olds)
        return {
            local: (
                local.read_text(encoding="utf-8"),
                _new_form(project, local, new, replaced) or "",
            )
            for local, new, _, _ in differs
            if local.read_text(encoding="utf-8") not in (olds.get(local), migrated.get(local))
        }


type _Pair = tuple[Path, Path, tuple[str, ...], Path]
"""A file of the project, the file of the new kit, the folders of the file in the kit, the path."""


def _template_pairs(project: Project, source: Path) -> tuple[_Pair, ...]:
    """Return each template of the project with its file in the new kit.

    Args:
        project: The project.
        source: The checkout of the new kit.

    Returns:
        The pairs.
    """
    bases = ("specs/.templates", ".specs/templates")
    return tuple(
        (project.templates_dir / rel, templates(source) / rel, bases, rel)
        for rel in _rel_files(project.templates_dir)
    )


def _skill_pairs(project: Project, source: Path) -> tuple[_Pair, ...]:
    """Return each file of a skill of the kit in the project with its file in the new kit.

    Args:
        project: The project.
        source: The checkout of the new kit.

    Returns:
        The pairs, or nothing when the switch `skills` is off.
    """
    folder = project.root / ".claude" / "skills"
    names = (s.name for s in sorted(folder.glob("spezi-*")) if project.config.on("skills"))
    kit = source / ".claude" / "skills"
    return tuple(
        (folder / name / rel, kit / name / rel, (f".claude/skills/{name}",), rel)
        for name in names
        for rel in _rel_files(folder / name)
    )


def _new_form(
    project: Project, local: Path, new: Path, replaced: Mapping[str, tuple[str, ...]]
) -> str | None:
    """Return the text of a file of the new kit in the form of the project.

    Args:
        project: The project.
        local: The file of the project.
        new: The file of the new kit.
        replaced: The project specs that replace each rule of a copy.

    Returns:
        The text, or None when the new kit has no such file.
    """
    return (
        _project_form(project, local, new.read_text(encoding="utf-8"), replaced)
        if new.is_file()
        else None
    )


def _changed_ci_file(
    project: Project, old: str, new: str, history: History
) -> Mapping[Path, tuple[str, str]]:
    """Return the CI file when a person changed it, with its text and its new text (spec 000298).

    The file is changed when it is not the same as the CI file of the kit at `old`, also after
    the migrations of the project, and not the same as the new CI file (spec 000318).

    Args:
        project: The project.
        old: The commit of the kit in `spezi.lock`.
        new: The new commit of the kit.
        history: Returns a clone of the kit with its history.

    Returns:
        The local text and the new text of the CI file, or nothing.
    """
    job = ci_file(project.config.forge, project.config.on("ci"))
    path = project.root / job[1] if job else None
    if job is None or path is None or not path.is_file():
        return {}
    branch = project.config.base_ref.removeprefix("origin/")
    local = path.read_text(encoding="utf-8")
    fresh = package_data(job[0]).replace("{ref}", new).replace("{branch}", branch)
    if local == fresh:
        return {}
    with checkout(KIT_REPO, old) as before:
        olds = tuple(
            f.read_text(encoding="utf-8").replace("{ref}", old).replace("{branch}", branch)
            for f in before.glob(f"src/*/data/{job[0]}")
        )
        migrated = tuple(
            _migrated(project, history, old, before, {path: text}).get(path) for text in olds
        )
    return {} if local in (*olds, *migrated) else {path: (local, fresh)}


def _migrated(
    project: Project, history: History, old: str, before: Path, texts: Mapping[Path, str]
) -> Mapping[Path, str]:
    """Return files of the kit at `old` after the migrations that the project needs (spec 000318).

    The migrations run in a copy of the project with a new git repository and with the rules
    of the kit at `old` below the copy of the kit, so that they know its numbers. Each file of
    the kit is at the place where the kit at `old` puts it.

    Args:
        project: The project.
        history: Returns a clone of the kit with its history.
        old: The commit of the kit in `spezi.lock`.
        before: The checkout of the kit at `old`.
        texts: The text of each file in the kit at `old`, by its path in the project now.

    Returns:
        The text of each file after the migrations; nothing when no migration is pending.
    """
    todo = pending(history, old)
    if not todo or not texts:
        return {}
    renamed = any(m.commit == NAME_COMMIT for m in todo)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(project.root, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        run_command("git", "init", "-q", str(root))
        old_rules = root / project.upstream_dir.relative_to(project.root) / KIT_REPO / ".old"
        for rules in (before / "specs", before / ".specs"):
            if rules.is_dir():
                shutil.copytree(rules, old_rules / rules.name)
        for local, text in texts.items():
            _place(root, local.relative_to(project.root).as_posix(), text, renamed)
        with recording(), undoing():
            migrate_project(history, root, old)
        return {
            local: (root / local.relative_to(project.root)).read_text(encoding="utf-8")
            for local in texts
            if (root / local.relative_to(project.root)).is_file()
        }


def _place(root: Path, rel: str, text: str, renamed: bool) -> None:
    """Write a file of the old kit into a copy of the project, with its old name when it had one.

    Args:
        root: The root of the copy.
        rel: The path of the file now, relative to the root.
        text: The text of the file in the old kit.
        renamed: True when the migration to the name spezi is pending.
    """
    names = _old_names(rel) if renamed else ()
    renames = tuple(new for _, new in OLD_PATHS.items() if rel == new or rel.startswith(f"{new}/"))
    for new in renames if names else ():
        shutil.rmtree(root / new) if (root / new).is_dir() else (root / new).unlink(missing_ok=True)
    target = root / (names[0] if names else rel)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _old_names(rel: str) -> tuple[str, ...]:
    """Return the paths of a file before the change of the name to spezi (migration 5).

    Args:
        rel: The path of the file now, relative to the root of a project or of the kit.

    Returns:
        The old paths.
    """
    return tuple(
        old + rel[len(new) :]
        for old, new in OLD_PATHS.items()
        if rel == new or rel.startswith(f"{new}/")
    )


def _project_form(
    project: Project, path: Path, text: str, replaced: Mapping[str, tuple[str, ...]]
) -> str:
    """Return a text of the kit as the project holds it.

    Args:
        project: The project.
        path: The file of the project.
        text: The text of the kit.
        replaced: The project specs that replace each rule of a copy.

    Returns:
        The text with the foreign short form and the replacing project specs for a skill
        (spec 000017, 000355), else the text as it is.
    """
    return (
        resolve_replaced(for_project(project.config.upstream, text), replaced)
        if path.is_relative_to(project.root / ".claude" / "skills") and path.suffix == ".md"
        else text
    )


def _rel_files(folder: Path) -> tuple[Path, ...]:
    """Return the files below a folder, relative to it.

    Args:
        folder: The folder.

    Returns:
        The paths, sorted; nothing when the folder does not exist.
    """
    return (
        tuple(sorted(p.relative_to(folder) for p in folder.rglob("*") if p.is_file()))
        if folder.is_dir()
        else ()
    )


def _keep_answers(
    project: Project, changed: Mapping[Path, tuple[str, str]], ask: Ask
) -> Mapping[Path, str]:
    """Ask for each changed template, skill and CI file: overwrite, keep or cancel (spec 000085).

    Args:
        project: The project.
        changed: The local text and the new text of each changed file.
        ask: The questions.

    Returns:
        The local text of each file that stays.

    Raises:
        StopError: A file changed, and nobody can answer.
        CancelledError: The user cancelled.
    """
    if changed and not ask.interactive:
        names = ", ".join(str(p.relative_to(project.root)) for p in changed)
        raise StopError(f"a person changed {names}; run spezi update on a terminal without --yes")
    return {
        path: local
        for path, (local, new) in changed.items()
        if _keeps(str(path.relative_to(project.root)), local, new, ask)
    }


class _Answer(StrEnum):
    """The answer for a changed template or skill."""

    OVERWRITE = "overwrite"
    KEEP = "keep"
    CANCEL = "cancel"


def _keeps(rel: str, local: str, new: str, ask: Ask) -> bool:
    """Show the diff of one changed file and ask if the local text stays (spec 000085).

    Args:
        rel: The path of the file, relative to the project.
        local: The local text.
        new: The text of the kit.
        ask: The questions.

    Returns:
        True when the local text stays.

    Raises:
        CancelledError: The user cancelled.
    """
    ask.show(
        "".join(
            difflib.unified_diff(
                local.splitlines(keepends=True),
                new.splitlines(keepends=True),
                f"{rel} (yours)",
                f"{rel} (kit)",
            )
        )
    )
    match _Answer(ask.select(f"{rel} changed. What to do?", tuple(_Answer), _Answer.KEEP)):
        case _Answer.KEEP:
            return True
        case _Answer.CANCEL:
            raise CancelledError("cancelled; no file changed")
        case _Answer.OVERWRITE:
            return False


def _with_new_folders(
    repo: str, include: tuple[str, ...], old_commit: str, source: Path, ask: Ask
) -> tuple[str, ...]:
    """Ask which new folders of a repository join `include` (spec 000085).

    Args:
        repo: The repository.
        include: The folders of the copy now.
        old_commit: The commit of the copy now.
        source: The checkout of the new commit.
        ask: The questions.

    Returns:
        The folders of `include` and the chosen new folders.
    """
    with checkout(repo, old_commit) as before:
        old = set(_two_levels(before / "specs"))
    fresh = tuple(
        f for f in _two_levels(source / "specs") if f not in old and not _covered(f, include)
    )
    added = (
        ask.checkbox(f"New folders of {repo} for include?", tuple((f, False) for f in fresh))
        if fresh
        else ()
    )
    return _normal_include((*include, *added))


def _update_review(
    project: Project,
    repo: str,
    ref: str,
    include: tuple[str, ...],
    ask: Ask,
    history: History,
    recursive: bool = False,
) -> Review:
    """Return the questions of `update` for one repository (spec 000085).

    Args:
        project: The project.
        repo: The repository.
        ref: The new ref.
        include: The folders of the copy now.
        ask: The questions.
        history: Returns a clone of the kit with its history.
        recursive: True for `-r`: copy each new transitive upstream without a question.

    Returns:
        The function that asks before the copy.
    """

    def review(source: Path, commit: str) -> _Plan:
        """Ask for the new folders, the transitive upstreams and the run.

        Args:
            source: The checkout of the new commit.
            commit: The new commit.

        Returns:
            The folders and the transitive upstreams to copy.

        Raises:
            CancelledError: The user does not run the command.
        """
        entry = read_lock(project.root).get(repo)
        chosen = (
            _with_new_folders(repo, include, entry.commit, source, ask)
            if include and ask.interactive and entry is not None
            else include
        )
        named = read_lock(source)
        now = project.config.transitive.get(repo, ())
        offered = tuple(r for r in offers(project, repo, named) if r not in now)
        picked = _ask_transitive(ask, repo, offered, recursive)
        transitive = tuple(sorted({*(r for r in now if r in named), *picked}))
        new = rules_in(source / "specs", repo, chosen, _own_folders(source, chosen))
        broken = broken_references(project, repo, new)
        if broken:
            ask.show("\n".join(broken))
        if broken and not ask.confirm(
            "Update anyway?",
            False,
            risk=f"the new version of {repo} replaces or removes rules that project rules name",
        ):
            raise CancelledError(f"cancelled; the copy of {repo} did not change")
        changed = (
            {
                **_changed_kit_files(project, source, entry.commit, history),
                **_changed_ci_file(project, entry.commit, commit, history),
            }
            if repo == KIT_REPO and entry is not None
            else {}
        )
        keep = _keep_answers(project, changed, ask) if changed else dict[Path, str]()
        return _Plan(chosen, keep, transitive if transitive != tuple(sorted(now)) else None)

    return review


def _migrate_all(project: Project, history: History, own: str) -> tuple[str, ...]:
    """Run the migrations of the kit on the project and on each copy.

    Args:
        project: The project.
        history: Returns a clone of the kit with its history.
        own: The kit commit of the project.

    Returns:
        The lines of the migrations.
    """
    copies = sorted(Project.open(project.root).copies())
    in_copies = (d for c in copies for d in migrate_copy(history, project.upstream_dir / c, own))
    return (*migrate_project(history, project.root, own), *in_copies)


def update(
    project: Project,
    repo: str | None,
    ref: str | None,
    ask: Ask | None = None,
    recursive: bool = False,
) -> tuple[tuple[tuple[str, str, bool], ...], tuple[str, ...], tuple[str, ...]]:
    """Resolve the ref of one or of each repository again, and replace its copy (spec 000067).

    With `ref`, the command first sets `ref` in `spezi.toml`. The kit comes first, so that a
    different repository is measured against the new kit.

    Args:
        project: The project.
        repo: The repository, `kit`, or None for each repository of `spezi.toml`.
        ref: The new tag, branch or commit, or None to resolve the ref of `spezi.toml` again.
        ask: The questions, or None to take the proposals.
        recursive: True for `-r`: copy each new transitive upstream without a question.

    Returns:
        The repository, its new commit and whether the commit is not the one of `spezi.lock`
        before, for each update, the migrations that ran, and the hints (spec 000372, 000374).

    Raises:
        KitError: The repository is not in `spezi.toml`, or git fails.
    """
    questions = ask or Proposals()
    name = None if repo is None else _repo_name(repo)
    if name is not None:
        _check_repo(name)
    if name is None and ref is not None:
        raise KitError("usage: spezi update [<repo> [<ref>]]")
    with _ref_hint("update"), lazy_history() as history:
        own = own_ref(project)
        check_program(history, own)
        migrated = (
            _migrate_all(project, history, own)
            if name in (None, KIT_REPO) and own is not None
            else ()
        )
        upstream = Project.open(project.root).config.upstream
        if name is not None and name not in upstream:
            raise KitError(f"{name} is not in spezi.toml; run spezi add {name} <ref>")
        targets = (name,) if name is not None else tuple(sorted(upstream))
        kit = tuple(
            _update_copy(project, KIT_REPO, ref, questions, recursive, history, own)
            for target in targets
            if target == KIT_REPO
        )
        new_own = kit[0][0][1] if kit else own
        rest = tuple(
            _update_copy(project, target, ref, questions, recursive, history, new_own)
            for target in targets
            if target != KIT_REPO
        )
    results = (*kit, *rest)
    return (
        tuple(line for line, _, _ in results),
        tuple(dict.fromkeys((*migrated, *(d for _, copied, _ in results for d in copied)))),
        tuple(dict.fromkeys(h for _, _, hints in results for h in hints)),
    )


def _update_copy(
    project: Project,
    target: str,
    ref: str | None,
    questions: Ask,
    recursive: bool,
    history: History,
    own: str | None,
) -> tuple[tuple[str, str, bool], tuple[str, ...], tuple[str, ...]]:
    """Resolve the ref of one repository again and replace its copy (spec 000067).

    Args:
        project: The project.
        target: The repository.
        ref: The new tag, branch or commit, or None to resolve the ref of `spezi.toml` again.
        questions: The questions.
        recursive: True for `-r`: copy each new transitive upstream without a question.
        history: Returns a clone of the kit with its history.
        own: The kit commit of the project, or None.

    Returns:
        The repository, its new commit and whether the commit is not the one of `spezi.lock`
        before, the migrations that ran, and the hints.
    """
    current = Project.open(project.root)
    now = current.config.upstream.get(target)
    wanted_ref = (
        ref
        or (
            choose_ref(questions, target, now)
            if now and questions.interactive and _newer_tag(target, now)
            else None
        )
        or now
        or default_ref(target)
    )
    include = _normal_include(current.config.include.get(target, ()))
    fresh = Project.open(project.root)
    before = read_lock(fresh.root).get(target)
    fetch, hints = _limited(target, wanted_ref, history, given=ref is not None)
    review = _update_review(fresh, target, wanted_ref, include, questions, history, recursive)
    kit_files = target == KIT_REPO
    commit, copied, plan = _fetch_copy(
        fresh, target, fetch, include, history, own, kit_files=kit_files, review=review
    )
    chosen = plan.include
    write_repo(fresh, target, wanted_ref, chosen if chosen != include else None, plan.transitive)
    _lock(fresh, target, wanted_ref, commit, chosen)
    return (target, commit, before is None or before.commit != commit), copied, hints


def repo_error(repo: str) -> str | None:
    """Return why a repository name cannot be added, or None.

    Args:
        repo: The name.

    Returns:
        The error, or None when git can read the repository.
    """
    if not re.fullmatch(REPO, repo):
        return "type <host>/<group>/.../<repo>"
    try:
        run_command("git", "ls-remote", "--heads", f"https://{repo}.git")
    except KitError:
        return f"git cannot read https://{repo}.git"
    return None


def _add_review(
    project: Project,
    repo: str,
    ref: str,
    include: tuple[str, ...],
    ask: Ask,
    recursive: bool = False,
    proposal: tuple[str, ...] = (),
) -> Review:
    """Return the questions of `add` (spec 000085, 000317).

    Args:
        project: The project.
        repo: The repository.
        ref: The ref.
        include: The folders of `--include`.
        ask: The questions.
        recursive: True for `-r`: copy each transitive upstream without a question.
        proposal: The folders to tick at the start, or empty for all.

    Returns:
        The function that asks before the copy.
    """

    def review(source: Path, commit: str) -> _Plan:
        """Ask for the folders, the transitive upstreams and the run.

        Args:
            source: The checkout of the commit.
            commit: The commit.

        Returns:
            The folders and the transitive upstreams to copy.

        Raises:
            CancelledError: The user does not run the command.
        """
        choices, plain = folder_choices(source, proposal)
        picked = (
            ask.checkbox(f"Folders of {repo} to copy?", choices)
            if not include and choices
            else include
        )
        chosen = () if not include and frozenset(picked) == plain else _normal_include(picked)
        offered = offers(project, repo, read_lock(source))
        transitive = _ask_transitive(ask, repo, offered, recursive)
        skipped = () if recursive or ask.interactive else offered
        return _Plan(chosen, transitive=transitive, skipped=skipped)

    return review


def _chosen_repo(project: Project, ask: Ask) -> tuple[str, tuple[str, ...]]:
    """Ask for the repository of `add` from the known repositories (spec 000317).

    Args:
        project: The project.
        ask: The questions.

    Returns:
        The repository, and the folders of its `include`, or empty for a typed repository.

    Raises:
        NoRepoError: There is no terminal.
    """
    known = _known_repositories()
    if not ask.interactive:
        raise NoRepoError(no_repo_text(known))
    labels = {k.label: k for k in known}
    added = tuple(c for c, k in labels.items() if k.repo in project.config.upstream)
    choice = ask.select("Repository?", (*labels, OTHER_REPO), None, added)
    return (
        (labels[choice].repo, labels[choice].include)
        if choice in labels
        else (_repo_name(ask.text("Repository (<host>/<group>/.../<repo>)?", "", repo_error)), ())
    )


def add(
    project: Project,
    repo: str | None,
    ref: str | None,
    include: tuple[str, ...] = (),
    ask: Ask | None = None,
    recursive: bool = False,
) -> tuple[str, str, tuple[str, ...], tuple[str, ...]]:
    """Add the copy of a new repository (spec 000068).

    Args:
        project: The project.
        repo: The repository as `<host>/<group>/.../<repo>`, or None to ask for it.
        ref: The tag, the branch or the commit, or None for the tag with the highest version,
            else the default branch.
        include: The folders below `specs/` to copy, or empty for all.
        ask: The questions, or None to take the proposals.
        recursive: True for `-r`: copy each transitive upstream without a question.

    Returns:
        The repository, the commit of the new copy, the migrations that ran, and the hints.

    Raises:
        KitError: The repository is in `spezi.toml` already, it is the project itself
            (spec 000396), or git fails.
        NoRepoError: No repository and no terminal (spec 000317).
    """
    questions = ask or Proposals()
    name, proposal = (_repo_name(repo), ()) if repo else _chosen_repo(project, questions)
    _check_repo(name)
    if name in project.config.upstream:
        raise KitError(f"{name} is in spezi.toml; run spezi update {name} <ref>")
    if name == project.config.repo:
        raise KitError(SELF_ERROR.format(name=name))
    folders = _normal_include(include)
    wanted = ref or (
        choose_ref(questions, name, default_ref(name))
        if questions.interactive
        else default_ref(name)
    )
    with _ref_hint("add"), lazy_history() as history:
        own = own_ref(project)
        check_program(history, own)
        fetch, hints = _limited(name, wanted, history, given=ref is not None)
        review = _add_review(project, name, wanted, folders, questions, recursive, proposal)
        named = tuple(sorted({f.strip("/") for f in include}))
        commit, ran, plan = _fetch_copy(
            project, name, fetch, folders, history, own, kit_files=False, review=review, named=named
        )
    write_repo(project, name, wanted, plan.include, plan.transitive)
    _lock(project, name, wanted, commit, plan.include)
    return name, commit, ran, (*hints, *_skipped_hint(name, wanted, plan.skipped))


def _skipped_hint(repo: str, ref: str, skipped: tuple[str, ...]) -> tuple[str, ...]:
    """Return the hint for the transitive upstreams that `add` did not copy (spec 000308).

    Args:
        repo: The new direct upstream.
        ref: Its ref.
        skipped: The transitive upstreams without a copy.

    Returns:
        One hint, or none when each transitive upstream has a copy.
    """
    return (
        (
            f"hint: {repo} has transitive upstreams without a copy: {', '.join(skipped)};"
            f" run spezi update {repo} {ref} -r to copy them",
        )
        if skipped
        else ()
    )


def _not_added(project: Project, name: str) -> str:
    """Return the error of `spezi remove` for a repository that is not in `spezi.toml` (000310).

    Args:
        project: The project.
        name: The repository.

    Returns:
        The error. It names the direct upstreams of a repository of a list `transitive`.
    """
    directs = tuple(d for d, names in sorted(project.config.transitive.items()) if name in names)
    return (
        f"{name} is a transitive upstream of {', '.join(directs)};"
        f" remove {name} from its list transitive"
        if directs
        else f"{name} is not in spezi.toml"
    )


def remove(project: Project, repo: str) -> str:
    """Remove the copy of a repository, its table in `spezi.toml` and its entry in `spezi.lock`.

    Args:
        project: The project.
        repo: The repository.

    Returns:
        The full name of the repository.

    Raises:
        KitError: The repository is the kit, or it is not in `spezi.toml`.
    """
    name = _repo_name(repo)
    if name == KIT_REPO:
        raise KitError("the kit cannot be removed; switch its parts off in [features]")
    if name not in project.config.upstream:
        raise KitError(_not_added(project, name))
    try:
        write_settings(project.root, lambda doc: drop_repo(doc, name))
    except SettingError as error:
        raise KitError(str(error)) from error
    _drop_copy(project, name)
    drop_locked(
        project.root,
        frozenset(project.config.upstream) - {name}
        | frozenset(r for r, e in read_lock(project.root).items() if e.via),
    )
    return name
