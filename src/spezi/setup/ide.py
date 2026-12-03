"""`spezi setup-ide`: write the extension of the language server for Zed or VS Code (spec 000089).

The folder `.zed/spezi/` holds the source of the Zed extension, and `.vscode/spezi/` holds the
`.vsix` that the flake of the kit builds. Both hold `server.json` with the path of this program
and the suffixes of the code. The folder stays out of git.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from enum import StrEnum
from importlib import resources
from pathlib import Path

from spezi.changes import replace_tree_all, write_text
from spezi.setup.kit import KitError
from spezi.setup.lock import read_lock
from spezi.setup.start import start_command
from spezi.specs.project import KIT_REPO, Project
from spezi.ui.ask import Ask


class Editor(StrEnum):
    """An editor with an extension of the language server."""

    ZED = "zed"
    CODE = "code"


FOLDERS: Mapping[Editor, str] = {Editor.ZED: ".zed/spezi", Editor.CODE: ".vscode/spezi"}
_ZED_LANGUAGES: Mapping[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".js": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".nix": "Nix",
    ".sh": "Shell Script",
}
ZED_SOURCE = Path(__file__).parent.parent / "data" / "editors" / "zed"
_VSIX = "spezi.vsix"


def vsix() -> Path | None:
    """Return the `.vsix` of the VS Code extension that the flake of the kit built.

    The single-file program of a release holds the `.vsix` in its package data (spec 000091).

    Returns:
        The file of `SPEZI_VSIX`, else the file in the package data, or None when the program
        has none.
    """
    path = Path(os.environ.get("SPEZI_VSIX", ""))
    bundled = Path(str(resources.files("spezi").joinpath("data", _VSIX)))
    return next((p for p in (path, bundled) if p.name and p.is_file()), None)


def _server_json(project: Project) -> str:
    """Return the text of `server.json`.

    Args:
        project: The project.

    Returns:
        The JSON with `command`, the words that start the server (spec 000377), and
        `suffixes`.
    """
    entry = read_lock(project.root).get(KIT_REPO)
    command = [*start_command(entry.commit if entry is not None else None), "lsp"]
    data = {"command": command, "suffixes": sorted(project.config.code_suffixes)}
    return json.dumps(data, indent=2) + "\n"


def _zed_languages(suffixes: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return the language names of Zed for the suffixes, with Markdown first.

    Args:
        suffixes: The suffixes of the code.

    Returns:
        The language names, and a hint for each suffix without a name.
    """
    names = ("Markdown", *(_ZED_LANGUAGES[s] for s in suffixes if s in _ZED_LANGUAGES))
    skipped = tuple(
        f"{s}: Zed has no language name for this suffix; the extension skips it"
        for s in suffixes
        if s not in _ZED_LANGUAGES
    )
    return tuple(dict.fromkeys(names)), skipped


def _copy_plain(source: Path, target: Path) -> None:
    """Copy the files of a folder without their modes, so that a copy from the Nix store can change.

    Args:
        source: The folder to copy.
        target: The folder of the copy.
    """
    for path in sorted(p for p in source.rglob("*") if p.is_file()):
        copy = target / path.relative_to(source)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(path.read_bytes())


def _fill(folder: Path, project: Project, editor: Editor) -> tuple[str, ...]:
    """Write the files of the extension of one editor to an empty folder.

    Args:
        folder: The folder.
        project: The project.
        editor: `zed` or `code`.

    Returns:
        The hints.

    Raises:
        KitError: `code` and the program has no `.vsix`.
    """
    built = vsix()
    match editor, built:
        case Editor.ZED, _:
            names, hints = _zed_languages(tuple(sorted(project.config.code_suffixes)))
            _copy_plain(ZED_SOURCE, folder)
            template = (ZED_SOURCE / "extension.toml").read_text(encoding="utf-8")
            listed = ", ".join(json.dumps(n) for n in names)
            (folder / "extension.toml").write_text(
                template.replace("{languages}", listed), encoding="utf-8"
            )
        case Editor.CODE, Path():
            shutil.copyfile(built, folder / _VSIX)
            hints = ()
        case Editor.CODE, None:
            raise KitError(
                "this program has no VS Code extension; run spezi from the flake of the kit"
            )
    (folder / "server.json").write_text(_server_json(project), encoding="utf-8")
    return hints


def _git(project: Project, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in the project.

    Args:
        project: The project.
        *args: The arguments.

    Returns:
        The result.
    """
    return subprocess.run(
        ("git", *args), cwd=project.root, capture_output=True, text=True, check=False
    )


def ignore(project: Project, rel: str) -> None:
    """Add a folder to `.gitignore`, except when git tracks a file of it or ignores it already.

    Args:
        project: The project.
        rel: The folder from the root of the project.
    """
    tracked = _git(project, "ls-files", "--", rel).stdout.strip() != ""
    ignored = _git(project, "check-ignore", "-q", f"{rel}/").returncode == 0
    path = project.root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if not tracked and not ignored:
        write_text(path, f"{text}{'' if text.endswith('\n') or not text else '\n'}/{rel}/\n")


def write(project: Project, editor: Editor) -> tuple[str, ...]:
    """Write the whole folder of the extension of one editor again, and keep it out of git.

    Args:
        project: The project.
        editor: `zed` or `code`.

    Returns:
        The hints.
    """
    rel = FOLDERS[editor]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "extension"
        folder.mkdir()
        hints = _fill(folder, project, editor)
        replace_tree_all(folder, project.root / rel)
    ignore(project, rel)
    return hints


def refresh(project: Project) -> tuple[str, ...]:
    """Write each folder of an extension again that is in the project (spec 000067).

    Args:
        project: The project.

    Returns:
        The hints. A folder of VS Code stays when the program has no `.vsix`.
    """
    present = tuple(e for e, rel in FOLDERS.items() if (project.root / rel).is_dir())
    no_vsix = f"{FOLDERS[Editor.CODE]}/ stays: this program has no VS Code extension"
    return tuple(
        hint
        for editor in present
        for hint in (write(project, editor) if editor != Editor.CODE or vsix() else (no_vsix,))
    )


def setup(project: Project, editor: Editor, ask: Ask) -> tuple[str, tuple[str, ...]]:
    """Ask, write the folder of the extension, then install it in VS Code (spec 000089, 000363).

    Args:
        project: The project.
        editor: `zed` or `code`.
        ask: The questions.

    Returns:
        The message and the hints.
    """
    path = project.root / FOLDERS[Editor.CODE] / _VSIX
    run = (
        editor == Editor.CODE
        and ask.interactive
        and shutil.which("code") is not None
        and ask.confirm(f"Run code --install-extension {FOLDERS[Editor.CODE]}/{_VSIX}?", True)
    )
    hints = write(project, editor)
    done = (
        run
        and subprocess.run(("code", "--install-extension", str(path)), check=False).returncode == 0
    )
    return f"wrote {FOLDERS[editor]}/", (
        *hints,
        "installed the extension in VS Code" if done else _install_hint(editor),
    )


def _install_hint(editor: Editor) -> str:
    """Return how to install the extension in the editor.

    Args:
        editor: `zed` or `code`.

    Returns:
        The hint.
    """
    return (
        "in Zed, run the action `zed: install dev extension` and choose .zed/spezi/;"
        " Zed needs rustup to build the extension"
        if editor == Editor.ZED
        else f"install the extension: code --install-extension {FOLDERS[Editor.CODE]}/{_VSIX}"
    )
