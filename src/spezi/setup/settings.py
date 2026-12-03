"""Change the values of `spezi.toml` and keep its comments and its order (spec 000086).

`spezi configure` and the questions of `init` and `add` change `spezi.toml` with tomlkit, so
that only the values change.
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Callable, Mapping, MutableMapping
from pathlib import Path
from typing import cast

import tomlkit
from tomlkit.container import Container
from tomlkit.items import Table, Whitespace

from spezi.changes import write_text
from spezi.errors import SpeziError
from spezi.specs.project import (
    FEATURES,
    FORGES,
    REPO,
    SUFFIX_ERROR,
    Config,
    ConfigError,
    config_file,
    project_config,
)

type Value = str | int | bool | tuple[str, ...]

_TOP_KEYS: Mapping[str, str] = {
    "repo": "text",
    "forge": "text",
    "base_ref": "text",
    "code_dirs": "list",
    "code_suffixes": "list",
    "max_elements": "number",
    "ste": "switch",
    "own": "list",
}
SIMPLE: Mapping[str, str] = {**_TOP_KEYS, **{f"features.{name}": "switch" for name in FEATURES}}


NO_FORGE = "none"
"""The value of `forge` in the menu of `spezi configure` for no forge (spec 000086)."""


_TOML_MAX = 2**63 - 1
"""The highest whole number that TOML can hold."""


class SettingError(SpeziError):
    """A key or a value for `spezi.toml` is not valid."""


def parse_value(key: str, text: str) -> Value:
    """Return the value of a key from its plain form, for example `false` or `src,lib`.

    Args:
        key: The key, for example `features.mcp`.
        text: The plain form of the value.

    Returns:
        The value with the type of the key.

    Raises:
        SettingError: The key is unknown, or the text has the wrong form.
    """
    match SIMPLE.get(key), text.strip():
        case None, _:
            raise SettingError(
                f"spezi configure has no key {key!r}; the keys are {', '.join(SIMPLE)}"
            )
        case "switch", "true" | "false" as word:
            return word == "true"
        case "switch", _:
            raise SettingError(f"{key} must be true or false")
        case "number", word if re.fullmatch("[0-9]+", word) and 1 <= int(word) <= _TOML_MAX:
            return int(word)
        case "number", _:
            raise SettingError(f"{key} must be a whole number from 1 to {_TOML_MAX}")
        case "list", word if key == "code_suffixes" and not all(
            part.strip().startswith(".") for part in word.split(",") if part.strip()
        ):
            raise SettingError(SUFFIX_ERROR)
        case "list", word:
            return tuple(part.strip() for part in word.split(",") if part.strip())
        case "text", "":
            raise SettingError(f"{key} must not be empty")
        case "text", word if key == "forge" and word not in FORGES:
            raise SettingError(f"forge must be {', '.join(FORGES)}")
        case "text", word if key == "repo" and not re.fullmatch(REPO, word):
            raise SettingError("repo must be <host>/<group>/.../<repo>")
        case _, word:
            return word


def plain(value: Value) -> str:
    """Return the plain form of a value.

    Args:
        value: The value.

    Returns:
        The text, with commas between the entries of a list.
    """
    match value:
        case bool():
            return "true" if value else "false"
        case tuple():
            return ",".join(value)
        case _:
            return str(value)


def current(config: Config, key: str) -> Value:
    """Return the value of a key in the settings.

    Args:
        config: The settings.
        key: The key.

    Returns:
        The value.
    """
    match key.partition("."):
        case "features", ".", name:
            return config.on(name)
        case "code_suffixes", _, _:
            return tuple(sorted(config.code_suffixes))
        case "code_dirs", _, _:
            return config.code_dirs
        case "max_elements", _, _:
            return config.max_elements
        case "ste", _, _:
            return config.ste
        case "own", _, _:
            return config.own
        case "forge", _, _:
            return config.forge or NO_FORGE
        case "repo", _, _:
            return config.repo
        case _:
            return config.base_ref


def edit_text(text: str, change: Callable[[tomlkit.TOMLDocument], None]) -> str:
    """Return the text of `spezi.toml` after a change, with its comments and order.

    Args:
        text: The text of `spezi.toml`.
        change: Changes the document in place.

    Returns:
        The new text.

    Raises:
        SettingError: The new text breaks a rule of `spezi.toml`.
    """
    document = tomlkit.parse(text)
    change(document)
    new = tomlkit.dumps(document)
    with_trailing = new if new.endswith("\n") else f"{new}\n"
    _validate(with_trailing)
    return with_trailing


def _validate(text: str) -> None:
    """Fail when a text of `spezi.toml` breaks a rule of `spezi.toml`.

    Args:
        text: The text.

    Raises:
        SettingError: The text breaks a rule.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "spezi.toml"
        path.write_text(text, encoding="utf-8")
        try:
            project_config(path)
        except ConfigError as error:
            raise SettingError(str(error)) from error


def set_key(document: tomlkit.TOMLDocument, key: str, value: Value) -> None:
    """Set one key in a document of `spezi.toml`.

    Args:
        document: The document.
        key: The key, for example `features.mcp`.
        value: The value.
    """
    stored = list(value) if isinstance(value, tuple) else value
    match key.partition("."):
        case table, ".", name:
            existing = cast("Mapping[str, object]", document).get(table)
            target = (
                cast("MutableMapping[str, object]", existing)
                if isinstance(existing, MutableMapping)
                else tomlkit.table()
            )
            target[name] = stored
            if not isinstance(existing, MutableMapping):
                document[table] = target
        case _:
            document[key] = stored


def set_keys(document: tomlkit.TOMLDocument, values: tuple[tuple[str, Value], ...]) -> None:
    """Set several keys in a document of `spezi.toml`.

    Args:
        document: The document.
        values: Each key and its value.
    """
    for key, value in values:
        set_key(document, key, value)


def _last_item(container: Container) -> tuple[Container, int] | None:
    """Find the last item of a document that has text.

    Args:
        container: The container to start from.

    Returns:
        The container of the item and the index of the item in its body, or None without one.
    """
    at = max((i for i, (_, item) in enumerate(container.body) if item.as_string()), default=-1)
    item = container.body[at][1] if at >= 0 else None
    match item:
        case None:
            return None
        case Table():
            return _last_item(item.value)
        case _:
            return container, at


def _drop_last_empty_line(document: tomlkit.TOMLDocument) -> None:
    """Remove the one empty line at the end of a document, when there is one.

    Args:
        document: The document.
    """
    found = _last_item(document)
    if found is None:
        return
    body, at = found[0].body, found[1]
    text = body[at][1].as_string()
    if isinstance(body[at][1], Whitespace) and text.endswith("\n"):
        body[at] = (None, Whitespace(text[:-1]))


def drop_repo(document: tomlkit.TOMLDocument, repo: str) -> None:
    """Remove the table of one repository from a document of `spezi.toml`.

    The comments and empty lines after its last key belong to the next table, and stay there
    (spec 000309). The empty line before a table at the end of the document goes away with it.

    Args:
        document: The document.
        repo: The repository.
    """
    upstream = cast("Table | None", cast("Mapping[str, object]", document).get("upstream"))
    if upstream is None or repo not in upstream:
        return
    names = tuple(str(k) for k in upstream)
    at = names.index(repo)
    body = cast("Table", upstream[repo]).value.body
    last = max((i for i, (key, _) in enumerate(body) if key is not None), default=-1)
    rest = "".join(item.as_string() for _, item in body[last + 1 :])
    text = cast("Table", upstream[repo]).as_string()
    at_end = bool(text) and not rest and tomlkit.dumps(document).endswith(text)
    del upstream[repo]
    if at_end:
        _drop_last_empty_line(document)
    match names[at + 1 :], names[:at]:
        case (after, *_), _:
            table = cast("Table", upstream[after])
            table.trivia.indent = rest + table.trivia.indent
        case _ if rest:
            document.add(tomlkit.ws(rest))
        case _:
            pass


def set_repo(
    document: tomlkit.TOMLDocument,
    repo: str,
    ref: str,
    include: tuple[str, ...] | None,
    transitive: tuple[str, ...] | None = None,
) -> None:
    """Set `ref`, `include` and `transitive` of one repository. Add its table when it is missing.

    Args:
        document: The document of `spezi.toml`.
        repo: The repository.
        ref: The ref.
        include: The folders of the copy, empty for all, or None to keep `include` as it is.
        transitive: The transitive upstreams to copy, or None to keep `transitive` as it is.
    """
    if not isinstance(cast("Mapping[str, object]", document).get("upstream"), Table):
        document["upstream"] = tomlkit.table(is_super_table=True)
    upstream = cast("Table", document["upstream"])
    table = cast("Table", upstream[repo]) if repo in upstream else tomlkit.table()
    table["ref"] = ref
    match include:
        case None:
            pass
        case ():
            cast("MutableMapping[str, object]", table).pop("include", None)
        case _:
            table["include"] = [f"{f}/" for f in include]
    match transitive:
        case None:
            pass
        case ():
            cast("MutableMapping[str, object]", table).pop("transitive", None)
        case _:
            table["transitive"] = list(transitive)
    if repo not in upstream:
        upstream[repo] = table


def write_settings(root: Path, change: Callable[[tomlkit.TOMLDocument], None]) -> None:
    """Change `spezi.toml` of a project in place.

    Args:
        root: The root of the project.
        change: Changes the document in place.
    """
    path = config_file(root)
    write_text(path, edit_text(path.read_text(encoding="utf-8"), change))
