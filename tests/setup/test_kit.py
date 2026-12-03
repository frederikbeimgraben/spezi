"""Tests of `specs init`, `specs update` and `specs add` (spec 000066, 000067, 000068)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import cast

from conftest import RULES_REPO, Kit, git, write_rule

from spezi.setup.kit import chosen_include, command_error, copy_rules, folder_choices, write_repo
from spezi.specs.project import KIT_REPO, Project

KIT = "specs/.upstream/github.com/frederikbeimgraben/spezi"


def _config(project: Path) -> dict[str, object]:
    """Return the parsed `spezi.toml` of a project.

    Args:
        project: The root of the project.

    Returns:
        The settings.
    """
    return tomllib.loads((project / "spezi.toml").read_text(encoding="utf-8"))


def _lock(project: Path) -> dict[str, dict[str, object]]:
    """Return the upstream tables of `spezi.lock`.

    Args:
        project: The root of the project.

    Returns:
        The tables by repository.
    """
    value = tomllib.loads((project / "spezi.lock").read_text(encoding="utf-8"))["upstream"]
    assert isinstance(value, dict)
    return cast("dict[str, dict[str, object]]", value)


def _upstream(project: Path) -> dict[str, dict[str, object]]:
    """Return the upstream tables of `spezi.toml`.

    Args:
        project: The root of the project.

    Returns:
        The tables by repository.
    """
    value = _config(project)["upstream"]
    assert isinstance(value, dict)
    return cast("dict[str, dict[str, object]]", value)


def test_init_writes_the_kit_files(kit: Kit, project: Path) -> None:
    """`specs init` writes the settings, the kit copy, templates, skills, CI and MCP files."""
    assert _config(project)["forge"] == "github"
    assert _upstream(project)["github.com/frederikbeimgraben/spezi"]["ref"] == "main"
    assert _lock(project)["github.com/frederikbeimgraben/spezi"]["commit"] == kit.rev
    for name in (
        f"{KIT}/workflow/specs/process/000001_precedence.md",
        "specs/.templates/TEMPLATE.md",
        ".claude/skills/spezi-write/SKILL.md",
        ".github/workflows/spezi.yml",
        ".mcp.json",
        "specs/README.md",
        "spezi.lock",
    ):
        assert (project / name).is_file(), name


def test_init_ci_runs_on_the_base_branch(kit: Kit, project: Path) -> None:
    """The CI job runs for a push to the branch of `base_ref`."""
    assert "branches: [main]" in (project / ".github/workflows/spezi.yml").read_text(
        encoding="utf-8"
    )


def test_init_shows_no_flake_hint_without_a_flake(kit: Kit, empty: Path) -> None:
    """`spezi init` writes no flake and no `.envrc`, and shows no hint without a `flake.nix`."""
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    assert not any((empty / name).exists() for name in ("flake.nix", "flake.lock", ".envrc"))
    assert "inputs.spezi.url" not in result.out
    assert "devShell" not in result.out


def test_init_shows_the_flake_hints(kit: Kit, empty: Path) -> None:
    """`spezi init` keeps a `flake.nix` and shows the lines to add to it (spec 000370)."""
    flake = "{ outputs = _: { }; }\n"
    (empty / "flake.nix").write_text(flake, encoding="utf-8")
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    assert (empty / "flake.nix").read_text(encoding="utf-8") == flake
    assert not any((empty / name).exists() for name in ("flake.lock", ".envrc"))
    assert f'inputs.spezi.url = "github:frederikbeimgraben/spezi/{kit.rev}";' in result.out
    assert "hint: add spezi.packages.${system}.default to the packages of your devShell" in (
        result.out
    )


def test_update_shows_the_flake_hint(kit: Kit, project: Path) -> None:
    """`spezi update` keeps `flake.nix` and tells the new commit of the input (spec 000300)."""
    old = 'inputs.spezi.url = "github:frederikbeimgraben/spezi/0000000";\n'
    (project / "flake.nix").write_text(old, encoding="utf-8")
    result = kit.run(project, "update", "--raw")
    assert result.code == 0, result.out + result.err
    assert (project / "flake.nix").read_text(encoding="utf-8") == old
    assert f"hint: set the ref of the input spezi in flake.nix to {kit.rev}" in result.out
    new = f'inputs.spezi.url = "github:frederikbeimgraben/spezi/{kit.rev}";\n'
    (project / "flake.nix").write_text(new, encoding="utf-8")
    again = kit.run(project, "update", "--raw")
    assert again.code == 0, again.out + again.err
    assert "flake.nix" not in again.out


def test_init_keeps_the_files_that_exist(kit: Kit, empty: Path) -> None:
    """`spezi init` keeps a template, a skill file and the CI file that exist, with a hint."""
    mine = {
        "specs/.templates/TEMPLATE.md": "my template\n",
        "specs/.templates/MY-TEMPLATE.md": "mine\n",
        ".claude/skills/spezi-check/notes.md": "notes\n",
        ".github/workflows/spezi.yml": "name: mine\n",
    }
    for name, text in mine.items():
        (empty / name).parent.mkdir(parents=True, exist_ok=True)
        (empty / name).write_text(text, encoding="utf-8")
    result = kit.run(empty, "init", "--forge", "github", "--raw")
    assert result.code == 0, result.out + result.err
    assert {name: (empty / name).read_text(encoding="utf-8") for name in mine} == mine
    assert (empty / ".claude/skills/spezi-check/SKILL.md").is_file()
    for name in ("specs/.templates/TEMPLATE.md", ".github/workflows/spezi.yml"):
        assert f"hint: {name} exists; spezi init keeps it" in result.out


def test_init_takes_the_forge_from_the_remote(kit: Kit, empty: Path) -> None:
    """Without `--forge`, init reads the forge from `git remote origin`."""
    git(empty, "remote", "add", "origin", "https://codeberg.org/me/app.git", env=kit.env)
    result = kit.run(empty, "init", "--raw")
    assert result.code == 0, result.out + result.err
    assert _config(empty)["forge"] == "codeberg"
    assert (empty / ".forgejo/workflows/spezi.yml").is_file()


def test_init_reads_the_forge_from_the_host_only(kit: Kit, empty: Path) -> None:
    """The forge comes from the host of the remote, not from the path of the repository."""
    git(empty, "remote", "add", "origin", "git@github.com:me/gitlab-tools.git", env=kit.env)
    result = kit.run(empty, "init", "--raw")
    assert result.code == 0, result.out + result.err
    assert _config(empty)["forge"] == "github"


def test_init_stops_when_the_kit_is_there(kit: Kit, project: Path) -> None:
    """`specs init` stops with an error when `spezi.toml` exists."""
    result = kit.run(project, "init", "--forge", "github", "--raw")
    assert result.code == 1
    assert "spezi.toml exists" in result.err


def test_init_stops_when_the_folder_is_not_there(kit: Kit, empty: Path) -> None:
    """`spezi init` stops without a change when `<dir>` is missing or is a file (spec 000288)."""
    (empty / "file").write_text("text\n", encoding="utf-8")
    for name in ("missing/folder", "file"):
        result = kit.run(empty, "init", name, "-y", "--forge", "github", "--raw")
        assert result.code == 1
        assert f"spezi: {name} is no folder; fix the path, or make the folder first" in result.err
    assert not (empty / "missing").exists()


def test_add_copies_the_rules(kit: Kit, project: Path) -> None:
    """`specs add` copies the rules and writes the commit as `ref`."""
    result = kit.run(project, "add", RULES_REPO, kit.rules_rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert _upstream(project)[RULES_REPO]["ref"] == kit.rules_rev
    copy = project / "specs/.upstream" / RULES_REPO
    assert (copy / "style/python/naming/000001_snake-case.md").is_file()
    assert "[example.com/team/rules:000001](" in (project / "specs/README.md").read_text(
        encoding="utf-8"
    )


def test_add_with_include_copies_only_the_folders(kit: Kit, project: Path) -> None:
    """`specs add` with `--include` copies only these folders and writes `include`."""
    result = kit.run(project, "add", RULES_REPO, kit.rules_rev, "--include", "agents/", "--raw")
    assert result.code == 0, result.out + result.err
    copy = project / "specs/.upstream" / RULES_REPO
    assert (copy / "agents/work/tests/000002_run-tests.md").is_file()
    assert not (copy / "style").exists()
    assert _upstream(project)[RULES_REPO]["include"] == ["agents/"]


def test_add_stops_for_a_missing_folder_inside_an_other_include(kit: Kit, project: Path) -> None:
    """A missing folder of `--include` stops `add`, also below a different folder (spec 000307)."""
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    result = kit.run(
        project,
        "add",
        RULES_REPO,
        kit.rules_rev,
        "--include",
        "agents/",
        "--include",
        "agents/nope/",
        "--raw",
    )
    assert result.code == 1
    assert "has no folder specs/agents/nope" in result.err
    assert (project / "spezi.toml").read_text(encoding="utf-8") == before


def test_init_leaves_out_the_own_folders_of_the_kit(kit: Kit, project: Path) -> None:
    """The copy of the kit holds no folder of `own` in the `spezi.toml` of the kit."""
    assert (project / KIT / "conventions").is_dir()
    assert not (project / KIT / "requirements").exists()
    assert not (project / KIT / "workflow/kit").exists()
    assert (project / KIT / "workflow/specs").is_dir()


def test_add_copies_an_own_folder_that_include_names(kit: Kit, project: Path) -> None:
    """A copy leaves out each folder of `own`, except a folder that `include` names."""
    (kit.rules / "spezi.toml").write_text('own = ["style/"]\n', encoding="utf-8")
    rev = kit.commit_rules()
    copy = project / "specs/.upstream" / RULES_REPO
    try:
        assert kit.run(project, "add", RULES_REPO, rev, "--raw").code == 0
        assert (copy / "agents/work/tests/000002_run-tests.md").is_file()
        assert not (copy / "style").exists()
        assert kit.run(project, "remove", RULES_REPO, "--raw").code == 0
        result = kit.run(project, "add", RULES_REPO, rev, "--include", "style/python/", "--raw")
        assert result.code == 0, result.out + result.err
        assert (copy / "style/python/naming/000001_snake-case.md").is_file()
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)


def test_a_ref_that_git_cannot_find_gives_one_line(kit: Kit, project: Path) -> None:
    """A short commit or a missing branch stops `add` and `update` with one line (spec 000379)."""
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    short = kit.rules_rev[:7]
    added = kit.run(project, "add", RULES_REPO, short, "-y", "--raw")
    assert added.code == 1
    assert added.err == (
        f"spezi: {RULES_REPO} has no ref {short!r}; give a tag, a branch or a full commit:"
        f" spezi add {RULES_REPO} <ref>\n"
    )
    updated = kit.run(project, "update", "kit", "gone-branch", "-y", "--raw")
    assert updated.code == 1
    assert f"spezi update {KIT_REPO} <ref>" in updated.err
    assert (project / "spezi.toml").read_text(encoding="utf-8") == before


def test_add_stops_for_a_repository_in_the_settings(kit: Kit, project: Path) -> None:
    """`specs add` stops with an error when the repository is in `spezi.toml` already."""
    assert kit.run(project, "add", RULES_REPO, kit.rules_rev, "--raw").code == 0
    result = kit.run(project, "add", RULES_REPO, kit.rules_rev, "--raw")
    assert result.code == 1
    assert "is in spezi.toml" in result.err


def test_add_stops_for_the_project_itself(kit: Kit, project: Path) -> None:
    """`spezi add` stops when the repository is `repo` of `spezi.toml` (spec 000396)."""
    assert kit.run(project, "configure", "repo", RULES_REPO, "--raw").code == 0
    before = (project / "spezi.toml").read_text(encoding="utf-8")
    result = kit.run(project, "add", RULES_REPO, kit.rules_rev, "--raw")
    assert result.code == 1
    assert (
        f"{RULES_REPO} is this project (repo in spezi.toml); a project cannot add itself"
        in result.err
    )
    assert (project / "spezi.toml").read_text(encoding="utf-8") == before
    assert not (project / "specs" / ".upstream" / RULES_REPO).exists()


def test_a_table_for_the_project_itself_stops_each_command(kit: Kit, project: Path) -> None:
    """A table in `spezi.toml` for `repo` is an error of `spezi check` (spec 000396)."""
    assert kit.run(project, "add", RULES_REPO, kit.rules_rev, "--raw").code == 0
    path = project / "spezi.toml"
    path.write_text(f'repo = "{RULES_REPO}"\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
    result = kit.run(project, "check", "--raw")
    assert result.code == 1
    assert "a project cannot add itself" in result.err


def test_update_replaces_the_copy_and_keeps_include(kit: Kit, project: Path) -> None:
    """`specs update` replaces the copy, sets the new commit and keeps `include`."""
    assert kit.run(project, "add", RULES_REPO, kit.rules_rev, "--include", "agents/").code == 0
    write_rule(
        kit.rules,
        "agents/work/tests",
        "000003",
        "small-commits",
        "An agent makes small commits",
        "agent",
        "An agent must make small commits.",
    )
    rev = kit.commit_rules()
    try:
        result = kit.run(project, "update", RULES_REPO, rev, "--raw")
        assert result.code == 0, result.out + result.err
        assert _upstream(project)[RULES_REPO] == {"ref": rev, "include": ["agents/"]}
        assert (
            project / "specs/.upstream" / RULES_REPO / "agents/work/tests/000003_small-commits.md"
        ).is_file()
        assert f"M {'specs/.upstream/' + RULES_REPO}" not in result.out
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)


def test_update_stops_for_an_unknown_repository(kit: Kit, project: Path) -> None:
    """`specs update` stops with an error when the repository is not in `spezi.toml`."""
    result = kit.run(project, "update", RULES_REPO, kit.rules_rev, "--raw")
    assert result.code == 1
    assert "is not in spezi.toml" in result.err


def test_update_of_the_kit_runs_the_check(kit: Kit, project: Path) -> None:
    """`specs update` of the kit replaces the kit files and prints the report of the check."""
    result = kit.run(project, "update", "kit", kit.rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert f"github.com/frederikbeimgraben/spezi is up to date at {kit.rev}" in result.out
    assert re.search(r"0 specs, [1-9][0-9]* upstream, 0 errors", result.out)


def test_add_without_ref_takes_the_default_branch(kit: Kit, project: Path) -> None:
    """`specs add` without a ref writes the default branch as `ref` and its commit to the lock."""
    result = kit.run(project, "add", RULES_REPO, "--raw")
    assert result.code == 0, result.out + result.err
    assert _upstream(project)[RULES_REPO]["ref"] == "main"
    assert _lock(project)[RULES_REPO]["commit"] == kit.rules_rev


def test_update_without_arguments_updates_each_repository(kit: Kit, project: Path) -> None:
    """`specs update` resolves the ref of each repository again and keeps the refs."""
    assert kit.run(project, "add", RULES_REPO, "main").code == 0
    write_rule(
        kit.rules,
        "agents/work/tests",
        "000003",
        "small-commits",
        "An agent makes small commits",
        "agent",
        "An agent must make small commits.",
    )
    rev = kit.commit_rules()
    try:
        result = kit.run(project, "update", "--raw")
        assert result.code == 0, result.out + result.err
        assert _upstream(project)[RULES_REPO]["ref"] == "main"
        assert _lock(project)[RULES_REPO]["commit"] == rev
        assert f"updated {RULES_REPO} to {rev}" in result.out
        assert f"github.com/frederikbeimgraben/spezi is up to date at {kit.rev}" in result.out
    finally:
        git(kit.rules, "reset", "-q", "--hard", kit.rules_rev, env=kit.env)


def test_update_reads_a_ref_without_spaces(kit: Kit, project: Path) -> None:
    """`specs update` sets the ref of a table that writes `ref="..."` without spaces."""
    assert kit.run(project, "add", RULES_REPO, kit.rules_rev).code == 0
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(f'ref = "{kit.rules_rev}"', f'ref="{kit.rules_rev}"'))
    result = kit.run(project, "update", RULES_REPO, "main", "--raw")
    assert result.code == 0, result.out + result.err
    assert _upstream(project)[RULES_REPO]["ref"] == "main"


def test_update_writes_include_once(tmp_path: Path) -> None:
    """A new `include` replaces the `include` of the table and does not add a second key."""
    (tmp_path / "spezi.toml").write_text(
        f'forge = "github"\n[upstream."{RULES_REPO}"]\nref = "v1"\ninclude = ["style/"]\n',
        encoding="utf-8",
    )
    write_repo(Project.open(tmp_path), RULES_REPO, "v2", ("agents", "style"))
    assert _upstream(tmp_path)[RULES_REPO] == {"ref": "v2", "include": ["agents/", "style/"]}
    write_repo(Project.open(tmp_path), RULES_REPO, "v3")
    assert _upstream(tmp_path)[RULES_REPO] == {"ref": "v3", "include": ["agents/", "style/"]}


def test_a_copy_keeps_a_folder_named_upstream(tmp_path: Path) -> None:
    """A copy holds an area or a topic `upstream`, but no hidden folder and no top `upstream/`."""
    source = tmp_path / "source" / "specs"
    for name in (
        "workflow/upstream/process/000001_one.md",
        "upstream/github.com/o/r/README.md",
        ".templates/TEMPLATE.md",
    ):
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_text("text\n", encoding="utf-8")
    copy_rules(source.parent, Project.open(tmp_path), RULES_REPO)
    copy = tmp_path / "specs/.upstream" / RULES_REPO
    assert sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file()) == [
        "workflow/upstream/process/000001_one.md"
    ]


def test_init_gives_the_skills_the_foreign_short_form(kit: Kit, project: Path) -> None:
    """After init, the skills name the rules of the kit with the foreign short form."""
    text = (project / ".claude/skills/spezi-approve/SKILL.md").read_text(encoding="utf-8")
    assert "(spec github.com/frederikbeimgraben/spezi:000045)" in text
    assert "(spec 000045)" not in text


def test_update_of_the_kit_without_a_new_commit_changes_no_skill(kit: Kit, project: Path) -> None:
    """A second `spezi update` of the kit at the same commit lists no skill as changed."""
    result = kit.run(project, "update", "kit", "-y", "--raw")
    assert result.code == 0, result.out + result.err
    assert ".claude/skills/" not in result.out


def test_the_folder_checklist_unticks_the_own_folders(tmp_path: Path) -> None:
    """The own folders are unticked, and only a ticked own folder gives `include` (spec 000361)."""
    for folder in ("style/python", "requirements/cli"):
        (tmp_path / "specs" / folder).mkdir(parents=True)
    (tmp_path / "spezi.toml").write_text('own = ["requirements/"]\n', encoding="utf-8")
    choices, plain = folder_choices(tmp_path, ())
    assert choices == (
        ("requirements", False),
        ("requirements/cli", False),
        ("style", True),
        ("style/python", True),
    )
    assert chosen_include(("style", "style/python"), plain) == ()
    assert chosen_include(("requirements", "style"), plain) == ("requirements", "style")
    assert dict(folder_choices(tmp_path, ("requirements/",))[0])["requirements/cli"] is True


def test_add_names_the_repository_and_drops_dot_git(kit: Kit, project: Path) -> None:
    """`add <repo>.git` adds `<repo>` and says `added <repo> at <commit>` (spec 000304, 000387)."""
    result = kit.run(project, "add", f"{RULES_REPO}.git", kit.rules_rev, "--raw")
    assert result.code == 0, result.out + result.err
    assert f"added {RULES_REPO} at {kit.rules_rev}" in result.out
    upstream = tomllib.loads((project / "spezi.toml").read_text(encoding="utf-8"))["upstream"]
    assert RULES_REPO in upstream
    assert f"{RULES_REPO}.git" not in upstream


def test_a_repository_that_git_cannot_read_gets_a_clear_error() -> None:
    """A failed `git ls-remote` says that the repository is missing or has no access."""
    url = "https://example.com/a/missing.git"
    error = command_error(("git", "ls-remote", "--heads", url), "fatal: no password")
    assert error == (
        f"git cannot read {url}: it does not exist, or git has no access to it;"
        " fix the name, or give git access to it"
    )
    other = command_error(("git", "ls-remote", url), "Could not resolve host: x")
    assert other == f"git ls-remote {url} failed: Could not resolve host: x"
