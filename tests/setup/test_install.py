"""Tests of `specs install` (spec 000083) and of `spezi.lock` (spec 000082)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import KIT_SPEC_FIRST, ROOT, Kit, git, replace_spec_first

from spezi.setup import start
from spezi.setup.install import KIT_FILES
from spezi.setup.kit import tracked
from spezi.setup.start import start_command

COPY = "specs/.upstream/github.com/frederikbeimgraben/spezi"
RULE = f"{COPY}/workflow/specs/process/000001_precedence.md"
SKILL = ".claude/skills/spezi-check/SKILL.md"


def _changes(out: str) -> list[str]:
    """Return the lines of the changed files.

    Args:
        out: The output of the command.

    Returns:
        The lines that start with a mark.
    """
    return [line for line in out.splitlines() if line[:2] in {"A ", "M ", "D "}]


def test_install_changes_nothing_on_a_current_project(kit: Kit, project: Path) -> None:
    """`specs install` on a current project changes no file and finds no error."""
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not _changes(result.out)


def test_install_restores_a_changed_copy(kit: Kit, project: Path) -> None:
    """The check finds a changed copy, and `specs install` loads the copy again."""
    path = project / RULE
    before = path.read_text(encoding="utf-8")
    path.write_text(before + "More text.\n", encoding="utf-8")
    checked = kit.run(project, "check", "--raw")
    assert checked.code == 1
    assert "does not agree with its hash in spezi.lock" in checked.out
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {RULE}" in result.out
    assert path.read_text(encoding="utf-8") == before


def test_install_loads_a_missing_copy(kit: Kit, project: Path) -> None:
    """`specs install` loads a copy that does not exist at the commit of `spezi.lock`."""
    shutil.rmtree(project / "specs/.upstream")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert (project / RULE).is_file()


def test_install_writes_missing_kit_files(kit: Kit, project: Path) -> None:
    """`specs install` writes a missing template, CI file and `CLAUDE.md`."""
    for name in ("specs/.templates/TEMPLATE.md", ".github/workflows/spezi.yml", "CLAUDE.md"):
        (project / name).unlink()
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    for name in ("specs/.templates/TEMPLATE.md", ".github/workflows/spezi.yml", "CLAUDE.md"):
        assert f"A {name}" in result.out


def test_install_keeps_a_changed_template(kit: Kit, project: Path) -> None:
    """`specs install` keeps a template that is not the same as in the kit."""
    path = project / "specs/.templates/TEMPLATE.md"
    path.write_text("my template\n", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert path.read_text(encoding="utf-8") == "my template\n"


def test_install_stops_for_a_broken_mcp_file(kit: Kit, project: Path) -> None:
    """`specs install` stops with an error and keeps a `.mcp.json` that is no valid JSON."""
    path = project / ".mcp.json"
    path.write_text("{broken\n", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1, result.out + result.err
    assert "spezi: .mcp.json: no valid JSON:" in result.err
    assert "Traceback" not in result.err
    assert path.read_text(encoding="utf-8") == "{broken\n"


def test_install_stops_for_mcp_servers_that_are_no_object(kit: Kit, project: Path) -> None:
    """`specs install` stops with an error when `mcpServers` in `.mcp.json` is not an object."""
    path = project / ".mcp.json"
    path.write_text('{"mcpServers": []}\n', encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1, result.out + result.err
    assert "spezi: .mcp.json: mcpServers is not an object" in result.err
    assert path.read_text(encoding="utf-8") == '{"mcpServers": []}\n'


def test_install_adds_the_line_to_gitattributes(kit: Kit, project: Path) -> None:
    """`spezi install` adds the line for the copies and keeps the other lines."""
    path = project / ".gitattributes"
    path.write_text("*.png binary", encoding="utf-8")
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert path.read_text(encoding="utf-8") == "*.png binary\nspecs/.upstream/** -text\n"
    again = kit.run(project, "install", "--raw")
    assert not _changes(again.out)


def test_check_finds_a_missing_line_in_gitattributes(kit: Kit, project: Path) -> None:
    """`spezi check` finds a copy without the line in `.gitattributes`."""
    (project / ".gitattributes").unlink()
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert ".gitattributes: the line 'specs/.upstream/** -text' is missing" in result.out


def test_install_of_a_current_project_needs_no_network(kit: Kit, project: Path) -> None:
    """`spezi install` of a current project reads no repository (spec 000291)."""
    away = project.parent / "no-repository"
    offline = replace(
        kit,
        env={
            **kit.env,
            "GIT_CONFIG_KEY_0": f"url.{away}.insteadOf",
        },
    )
    result = offline.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not _changes(result.out)


def test_install_gives_the_kit_itself_its_mcp_entry(kit: Kit, empty: Path) -> None:
    """In the kit itself, `spezi install` writes `.mcp.json` and no `.envrc` (spec 000083)."""
    (empty / "spezi.toml").write_text(
        'repo = "github.com/frederikbeimgraben/spezi"\nforge = "github"\n', encoding="utf-8"
    )
    (empty / "specs").mkdir()
    result = kit.run(empty, "install", "--raw")
    assert result.code == 0, result.out + result.err
    servers = json.loads((empty / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert servers["spezi"] == {"command": "nix", "args": ["run", ".", "--", "mcp"]}
    assert not (empty / ".envrc").exists()


def test_install_names_the_replacing_spec_in_a_skill(kit: Kit, project: Path) -> None:
    """`spezi install` changes a reference in a skill to the spec that replaces it (spec 000355)."""
    git(project, "add", "-A")
    replace_spec_first(project)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {SKILL}" in result.out
    text = (project / SKILL).read_text(encoding="utf-8")
    assert "(spec 000001)" in text
    assert KIT_SPEC_FIRST not in text
    again = kit.run(project, "install", "--raw")
    assert again.code == 0, again.out + again.err
    assert not _changes(again.out)


def test_install_keeps_the_other_text_of_a_skill(kit: Kit, project: Path) -> None:
    """`spezi install` changes only the references in a skill that exists (spec 000355)."""
    path = project / SKILL
    path.write_text(path.read_text(encoding="utf-8") + "My own line.\n", encoding="utf-8")
    git(project, "add", "-A")
    replace_spec_first(project)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out + result.err
    text = path.read_text(encoding="utf-8")
    assert text.endswith("My own line.\n")
    assert "(spec 000001)" in text


def test_update_of_the_kit_keeps_the_replacing_spec_in_a_skill(kit: Kit, project: Path) -> None:
    """`spezi update` writes the skills with the spec that replaces a rule (spec 000355)."""
    git(project, "add", "-A")
    replace_spec_first(project)
    assert kit.run(project, "install", "--raw").code == 0
    result = kit.run(project, "update", "kit", kit.rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert f"M {SKILL}" not in result.out
    assert "(spec 000001)" in (project / SKILL).read_text(encoding="utf-8")


def _program(folder: Path) -> Path:
    """Write a program `spezi` that runs.

    Args:
        folder: The folder of the program.

    Returns:
        The program.
    """
    folder.mkdir(parents=True)
    path = folder / "spezi"
    path.write_text("#!/bin/sh\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_start_command_is_spezi_for_the_program_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The program `spezi` on `PATH` gives the command `spezi` (spec 000377)."""
    path = _program(tmp_path / "bin")
    monkeypatch.setattr(sys, "argv", [str(path)])
    monkeypatch.setenv("PATH", str(path.parent))
    assert start_command("a" * 40) == ("spezi",)


def test_start_command_is_nix_run_for_a_program_in_the_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program below the Nix store that is not on `PATH` gives `nix run` of the kit commit."""
    path = _program(tmp_path / "store" / "x-spezi" / "bin")
    monkeypatch.setattr(start, "NIX_STORE", tmp_path / "store")
    monkeypatch.setattr(sys, "argv", [str(path)])
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    commit = "b" * 40
    assert start_command(commit) == (
        "nix",
        "run",
        f"github:frederikbeimgraben/spezi/{commit}",
        "--",
    )


def test_start_command_skips_the_store_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder of the Nix store on `PATH` does not count as `PATH` (spec 000377)."""
    path = _program(tmp_path / "store" / "x-spezi" / "bin")
    monkeypatch.setattr(start, "NIX_STORE", tmp_path / "store")
    monkeypatch.setattr(sys, "argv", [str(path)])
    monkeypatch.setenv("PATH", str(path.parent))
    commit = "f" * 40
    assert start_command(commit) == (
        "nix",
        "run",
        f"github:frederikbeimgraben/spezi/{commit}",
        "--",
    )


def test_start_command_is_the_path_of_a_different_program(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program that is not on `PATH` and not in the Nix store gives its absolute path."""
    path = _program(tmp_path / "opt")
    monkeypatch.setattr(sys, "argv", [str(path)])
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert start_command("c" * 40) == (str(path),)


def test_start_command_is_the_path_of_a_program_with_a_different_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A program with the name of a release file gives its absolute path (spec 000377)."""
    path = _program(tmp_path / "opt").rename(tmp_path / "opt" / "spezi-linux-x86_64")
    monkeypatch.setattr(sys, "argv", [str(path)])
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert start_command("c" * 40) == (str(path),)


def test_start_command_is_spezi_for_a_binary_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A binary that starts with the name `spezi` from `PATH` gives `spezi` (spec 000377)."""
    path = _program(tmp_path / "bin")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(path))
    monkeypatch.setattr(sys, "argv", ["spezi"])
    monkeypatch.setenv("PATH", str(path.parent))
    assert start_command("e" * 40) == ("spezi",)


def test_start_command_is_the_path_of_a_binary_with_a_release_name_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A binary with a release name from `PATH` gives the path of the binary (spec 000377)."""
    path = _program(tmp_path / "bin").rename(tmp_path / "bin" / "spezi-linux-x86_64")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(path))
    monkeypatch.setattr(sys, "argv", ["spezi-linux-x86_64"])
    monkeypatch.setenv("PATH", str(path.parent))
    assert start_command("e" * 40) == (str(path),)


def test_start_command_is_spezi_for_a_module_of_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run as a module of Python gives the command `spezi` (spec 000377)."""
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "spezi" / "__main__.py")])
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert start_command("d" * 40) == ("spezi",)


def test_update_sets_the_commit_of_a_nix_run_entry(kit: Kit, project: Path) -> None:
    """`spezi update` sets the new kit commit in a `nix run` entry of the kit (spec 000298)."""
    path = project / ".mcp.json"
    old = {
        "command": "nix",
        "args": ["run", f"github:frederikbeimgraben/spezi/{'0' * 40}", "--", "mcp"],
    }
    path.write_text(json.dumps({"mcpServers": {"spezi": old}}), encoding="utf-8")
    result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    entry = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["spezi"]
    assert entry["args"] == ["run", f"github:frederikbeimgraben/spezi/{kit.rev}", "--", "mcp"]


def test_update_keeps_the_other_keys_of_the_mcp_entry(kit: Kit, project: Path) -> None:
    """`spezi update` sets only `command` and `args` and keeps keys like `env` (spec 000298)."""
    path = project / ".mcp.json"
    old = {
        "command": "nix",
        "args": ["run", f"github:frederikbeimgraben/spezi/{'0' * 40}", "--", "mcp"],
        "env": {"A": "1"},
    }
    path.write_text(json.dumps({"mcpServers": {"spezi": old}}), encoding="utf-8")
    result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    entry = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["spezi"]
    assert entry["env"] == {"A": "1"}
    assert entry["args"] == ["run", f"github:frederikbeimgraben/spezi/{kit.rev}", "--", "mcp"]


def test_update_keeps_a_different_mcp_entry(kit: Kit, project: Path) -> None:
    """`spezi update` keeps an entry that is not a `nix run` of the kit (spec 000298)."""
    path = project / ".mcp.json"
    own = {"command": "/opt/tools/spezi", "args": ["mcp"]}
    path.write_text(json.dumps({"mcpServers": {"spezi": own}}), encoding="utf-8")
    result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["spezi"] == own


def test_tracked_gives_a_folder_with_an_umlaut_as_it_is(tmp_path: Path) -> None:
    """`tracked` names a folder with other than ASCII letters without quotes and escapes."""
    (tmp_path / "grün").mkdir()
    (tmp_path / "grün/a.py").write_text("x\n", encoding="utf-8")
    subprocess.run(("git", "init", "-q"), cwd=tmp_path, check=True)
    subprocess.run(("git", "add", "-A"), cwd=tmp_path, check=True)
    assert tracked(tmp_path) == ("grün/a.py",)


def test_a_program_without_the_kit_files_loads_them_from_the_kit(kit: Kit, empty: Path) -> None:
    """A program that holds no file of the kit writes the templates and skills (spec 000398)."""
    bare = replace(kit, env={**kit.env, "SPEZI_KIT_SOURCE": str(empty.parent / "no-kit")})
    result = bare.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    assert all((empty / name).is_file() for name in KIT_FILES)
    (empty / "specs/.templates/TEMPLATE.md").unlink()
    again = bare.run(empty, "install", "--raw")
    assert again.code == 0, again.out + again.err
    assert "A specs/.templates/TEMPLATE.md" in _changes(again.out)


def test_a_program_without_the_kit_files_installs_without_network(kit: Kit, empty: Path) -> None:
    """With each file of the kit there, such a program reads no repository (spec 000291)."""
    bare = replace(kit, env={**kit.env, "SPEZI_KIT_SOURCE": str(empty.parent / "no-kit")})
    assert bare.run(empty, "init", "--forge", "github", "--raw").code == 0
    away = empty.parent / "no-repository"
    offline = replace(bare, env={**bare.env, "GIT_CONFIG_KEY_0": f"url.{away}.insteadOf"})
    result = offline.run(empty, "install", "--raw")
    assert result.code == 0, result.out + result.err
    assert not _changes(result.out)


def test_the_names_of_the_kit_files_are_the_files_of_the_kit() -> None:
    """`KIT_FILES` names each template and each skill file of the kit (spec 000398)."""
    found = sorted(
        path.relative_to(ROOT).as_posix()
        for folder in (ROOT / ".claude/skills", ROOT / "specs/.templates")
        for path in folder.rglob("*")
        if path.is_file()
    )
    assert list(KIT_FILES) == found
