"""`spezi configure`: change the settings of `spezi.toml` in a menu or by key (spec 000086).

The menu shows each key with its value, and each repository of `[upstream]`. A change stays in
memory until `save`. `save` writes `spezi.toml` with its comments, and the command then runs
`spezi install`. `discard` and Ctrl+C change no file.
"""

from __future__ import annotations

import tempfile
from collections.abc import Mapping, MutableMapping
from enum import StrEnum
from pathlib import Path
from typing import cast

import tomlkit
from tomlkit.items import Table

from spezi.changes import write_text
from spezi.setup.kit import (
    KitError,
    checkout,
    choose_ref,
    chosen_include,
    code_dir_choices,
    default_ref,
    detected_forge,
    folder_choices,
    repo_error,
    suffix_choices,
    tracked,
)
from spezi.setup.settings import (
    FORGES,
    NO_FORGE,
    SIMPLE,
    SettingError,
    Value,
    current,
    drop_repo,
    edit_text,
    parse_value,
    plain,
    set_key,
    set_repo,
)
from spezi.specs.project import KIT_REPO, SELF_ERROR, Config, ConfigError, Project, read_config
from spezi.ui.ask import Ask, CancelledError

NO_CHOICES = "nothing to choose; the value stays"


class _Menu(StrEnum):
    """The fixed lines of the menu of `spezi configure`."""

    ADD = "add a repository"
    SAVE = "save"
    DISCARD = "discard"


class _RepoAction(StrEnum):
    """What `spezi configure` changes for one repository."""

    REF = "ref"
    INCLUDE = "include"
    REMOVE = "remove"
    BACK = "back"


def set_value(project: Project, key: str, text: str) -> str:
    """Set one key of `spezi.toml` from its plain form, without questions.

    Args:
        project: The project.
        key: The key, for example `features.mcp`.
        text: The plain form of the value, for example `false` or `src,lib`.

    Returns:
        The message, for example `features.mcp = false`.

    Raises:
        KitError: The key or the value is not valid.
    """
    try:
        value = parse_value(key, text)
        new = edit_text(
            project.config_path.read_text(encoding="utf-8"), lambda d: set_key(d, key, value)
        )
    except SettingError as error:
        raise KitError(str(error)) from error
    write_text(project.config_path, new)
    return f"{key} = {plain(value)}"


def _config_of(text: str) -> Config:
    """Return the settings of a text of `spezi.toml`, or the defaults when it is not valid.

    Args:
        text: The text.

    Returns:
        The settings.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "spezi.toml"
        path.write_text(text, encoding="utf-8")
        try:
            return read_config(path)
        except ConfigError:
            return Config()


def _repos(document: tomlkit.TOMLDocument) -> dict[str, Table]:
    """Return the table of each repository of `[upstream]`.

    Args:
        document: The document of `spezi.toml`.

    Returns:
        The tables.
    """
    upstream = cast("Mapping[str, object]", document).get("upstream")
    return (
        {k: v for k, v in cast("Mapping[str, object]", upstream).items() if isinstance(v, Table)}
        if isinstance(upstream, Table)
        else {}
    )


def _repo_line(repo: str, table: Table) -> str:
    """Return the menu line of one repository.

    Args:
        repo: The repository.
        table: Its table.

    Returns:
        The line.
    """
    fields = cast("Mapping[str, object]", table)
    include = cast("list[str]", fields.get("include", []))
    return f"upstream {repo}: ref = {fields.get('ref', '')}" + (
        f", include = {','.join(include)}" if include else ""
    )


def _checklist[T](
    ask: Ask, message: str, choices: tuple[tuple[str, bool], ...], now: T
) -> tuple[str, ...] | T:
    """Ask a checklist, or keep the value when the checklist has no choices.

    Args:
        ask: The questions.
        message: The question.
        choices: Each choice and True when it is checked at the start.
        now: The value now.

    Returns:
        The checked choices, or the value now.
    """
    match choices:
        case ():
            ask.show(f"{message.rstrip('?')}: {NO_CHOICES}")
            return now
        case _:
            return ask.checkbox(message, choices)


def _own_choices(root: Path, own: tuple[str, ...]) -> tuple[tuple[str, bool], ...]:
    """Return the choices of the checklist for `own` (spec 000086).

    Args:
        root: The root of the project.
        own: The values of `spezi.toml`.

    Returns:
        Each folder directly below `specs/` that is not hidden and each value of `spezi.toml`,
        with True for a value of `spezi.toml`.
    """
    specs = root / "specs"
    found = (
        {f"{p.name}/" for p in specs.iterdir() if p.is_dir() and not p.name.startswith(".")}
        if specs.is_dir()
        else set[str]()
    )
    checked = {f"{o.strip('/')}/" for o in own}
    return tuple((name, name in checked) for name in sorted(found | checked))


def _ask_value(root: Path, key: str, now: Value, config: Config, ask: Ask) -> Value:
    """Ask for the new value of one key.

    Args:
        root: The root of the project.
        key: The key.
        now: The value now.
        config: The settings now.
        ask: The questions.

    Returns:
        The new value.
    """
    files = tracked(root)
    match SIMPLE[key], key:
        case "switch", _:
            return not now
        case _, "code_dirs":
            tops = dict(code_dir_choices(files, config.code_suffixes))
            names = sorted({*tops, *config.code_dirs})
            return _checklist(
                ask,
                "Folders with code?",
                tuple((n, n in config.code_dirs) for n in names),
                now,
            )
        case _, "own":
            return _checklist(
                ask,
                "Folders with the rules of this repository only?",
                _own_choices(root, config.own),
                now,
            )
        case _, "code_suffixes":
            offered = Config().code_suffixes | config.code_suffixes
            found = dict(suffix_choices(files, config.code_dirs, offered))
            return _checklist(
                ask,
                "File types of the code?",
                tuple((s, s in config.code_suffixes) for s in found),
                now,
            )
        case _:
            return parse_value(key, ask.text(f"{key}?", plain(now), lambda t: _error(key, t)))


def _change_key(
    root: Path, document: tomlkit.TOMLDocument, key: str, config: Config, ask: Ask
) -> None:
    """Ask for the new value of one key and set it (spec 000086).

    `none` for `forge` removes `forge` and sets `features.ci` to `false`. To set `features.ci`
    to `true` without `forge`, the forge comes first.

    Args:
        root: The root of the project.
        document: The document of `spezi.toml`.
        key: The key.
        config: The settings now.
        ask: The questions.
    """
    match key, current(config, key):
        case "forge", now:
            match ask.select("Forge?", (*FORGES, NO_FORGE), str(now)):
                case str(forge) if forge == NO_FORGE:
                    cast("MutableMapping[str, object]", document).pop("forge", None)
                    set_key(document, "features.ci", False)
                case forge:
                    set_key(document, "forge", forge)
        case "features.ci", False if config.forge is None:
            set_key(document, "forge", ask.select("Forge?", FORGES, detected_forge(root)))
            set_key(document, key, True)
        case _, now:
            set_key(document, key, _ask_value(root, key, now, config, ask))


def _error(key: str, text: str) -> str | None:
    """Return why a text is no value of a key, or None.

    Args:
        key: The key.
        text: The text.

    Returns:
        The error, or None.
    """
    try:
        parse_value(key, text)
    except SettingError as error:
        return str(error)
    return None


def _ask_include(repo: str, ref: str, now: tuple[str, ...], ask: Ask) -> tuple[str, ...]:
    """Ask for the folders of a copy, as `spezi add` does.

    Args:
        repo: The repository.
        ref: The ref.
        now: The folders now, or empty for all.
        ask: The questions.

    Returns:
        The folders, or empty for all.
    """
    with checkout(repo, ref) as source:
        choices, plain = folder_choices(source, now)
    return (
        chosen_include(ask.checkbox(f"Folders of {repo} to copy?", choices), plain)
        if choices
        else _checklist(ask, f"Folders of {repo} to copy?", choices, now)
    )


def _edit_repo(document: tomlkit.TOMLDocument, repo: str, ask: Ask) -> None:
    """Ask what to change for one repository: the ref, the folders, or remove it.

    Args:
        document: The document of `spezi.toml`.
        repo: The repository.
        ask: The questions.
    """
    table = cast("Mapping[str, object]", _repos(document)[repo])
    ref = str(table.get("ref", ""))
    include = tuple(f.strip("/") for f in cast("list[str]", table.get("include", [])))
    actions = tuple(a for a in _RepoAction if a != _RepoAction.REMOVE or repo != KIT_REPO)
    match _RepoAction(ask.select(f"{repo}: what to change?", actions, _RepoAction.BACK)):
        case _RepoAction.REF:
            set_repo(document, repo, choose_ref(ask, repo, ref), include)
        case _RepoAction.INCLUDE:
            set_repo(document, repo, ref, _ask_include(repo, ref, include, ask))
        case _RepoAction.REMOVE:
            drop_repo(document, repo)
        case _RepoAction.BACK:
            pass


def _add_repo(document: tomlkit.TOMLDocument, ask: Ask) -> None:
    """Ask for a new repository with the questions of `spezi add`.

    Args:
        document: The document of `spezi.toml`.
        ask: The questions.
    """
    repo = ask.text("Repository (<host>/<group>/.../<repo>)?", "", repo_error)
    if repo in _repos(document):
        ask.show(f"{repo} is in spezi.toml already")
        return
    if repo == _config_of(document.as_string()).repo:
        ask.show(SELF_ERROR.format(name=repo))
        return
    ref = choose_ref(ask, repo, default_ref(repo))
    set_repo(document, repo, ref, _ask_include(repo, ref, (), ask))


def configure(project: Project, ask: Ask) -> bool:
    """Show the menu of `spezi configure` until `save` or `discard` (spec 000086).

    After a change, the cursor stays on the line of the changed key or repository.

    Args:
        project: The project.
        ask: The questions.

    Returns:
        True when the command wrote `spezi.toml`.

    Raises:
        CancelledError: The user discarded the changes.
    """
    original = project.config_path.read_text(encoding="utf-8")
    document = tomlkit.parse(original)
    last: str = _Menu.SAVE
    while True:
        text = tomlkit.dumps(document)
        config = _config_of(text)
        keys = {f"{k} = {plain(current(config, k))}": k for k in SIMPLE}
        repos = {_repo_line(r, t): r for r, t in _repos(document).items()}
        lines = {**{k: line for line, k in keys.items()}, **{r: line for line, r in repos.items()}}
        picked = ask.select(
            "spezi.toml: what to change?", (*keys, *repos, *_Menu), lines.get(last, last)
        )
        last = keys.get(picked) or repos.get(picked) or picked
        match picked:
            case _Menu.SAVE:
                try:
                    new = edit_text(text, lambda _: None)
                except SettingError as error:
                    ask.show(str(error))
                    continue
                if new != original:
                    write_text(project.config_path, new)
                return new != original
            case _Menu.DISCARD:
                if text == original or ask.confirm("Discard the changes?", True):
                    raise CancelledError("discarded; no file changed")
            case _Menu.ADD:
                _add_repo(document, ask)
            case line if line in repos:
                _edit_repo(document, repos[line], ask)
            case line:
                _change_key(project.root, document, keys[line], config, ask)
