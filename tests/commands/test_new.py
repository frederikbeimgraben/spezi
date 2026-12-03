"""Tests of `specs new` (spec 000069, 000008)."""

from __future__ import annotations

from pathlib import Path

from conftest import Kit, git

from spezi.specs.project import parse_front_matter


def _new(kit: Kit, project: Path, *args: str) -> tuple[int, str, str]:
    """Run `specs new` with an owner.

    Args:
        kit: The kit.
        project: The root of the project.
        *args: The arguments after `new`.

    Returns:
        The exit code, stdout and stderr.
    """
    result = kit.run(project, "new", *args, "--owner", "someone", "--raw")
    return result.code, result.out, result.err


def test_new_writes_a_spec_that_passes_the_check(kit: Kit, project: Path) -> None:
    """`specs new` writes the next number, the keys and the scope, and the copy passes the check."""
    (project / "src").mkdir()
    code, out, err = _new(
        kit, project, "F", "app/login", "sign-in", "Sign in with a \\d key", "--scope", "src"
    )
    path = project / "specs/requirements/functional/app/login/000001_sign-in.md"
    text = path.read_text(encoding="utf-8")
    assert code == 0, out + err
    assert 'id: "000001"' in text
    assert "title: Sign in with a \\d key" in text
    assert "scope:\n  - src\n" in text
    assert "# Sign in with a \\d key" in text
    assert "A specs/requirements/functional/app/login/000001_sign-in.md" in out
    check = kit.run(project, "install", "--raw")
    assert "000001" not in check.out.replace("specs, 0 errors", "")


def test_new_writes_a_schema_for_a_json_protocol(kit: Kit, project: Path) -> None:
    """`specs new` writes a minimal JSON Schema next to a protocol with a JSON media type."""
    (project / "src").mkdir()
    code, out, err = _new(kit, project, "P", "api/events", "event", "An event", "--scope", "src")
    assert code == 0, out + err
    assert (project / "specs/protocols/api/events/000001_event.schema.json").is_file()


def test_new_stops_for_a_missing_scope_path(kit: Kit, project: Path) -> None:
    """`specs new` stops with an error and writes no file when a scope path does not exist."""
    code, _, err = _new(kit, project, "F", "app/login", "sign-in", "Sign in", "--scope", "nope")
    assert code == 1
    assert "nope" in err
    assert not (project / "specs/requirements").exists()


def test_new_needs_a_scope(kit: Kit, project: Path) -> None:
    """`--scope` is required."""
    code, _, err = _new(kit, project, "F", "app/login", "sign-in", "Sign in")
    assert code == 2
    assert "--scope" in err


def test_new_skips_the_numbers_of_the_copies(kit: Kit, project: Path) -> None:
    """The next number counts the rules of the project on the base branch, not the copies."""
    (project / "src").mkdir()
    (project / "src/app.py").write_text("x = 1\n", encoding="utf-8")
    git(project, "add", "-A", env=kit.env)
    git(project, "commit", "-q", "-m", "start", env=kit.env)
    git(project, "update-ref", "refs/remotes/origin/main", "HEAD", env=kit.env)
    code, out, err = _new(kit, project, "F", "app/login", "sign-in", "Sign in", "--scope", "src")
    assert code == 0, out + err
    assert (project / "specs/requirements/functional/app/login/000001_sign-in.md").is_file()


def test_new_takes_the_owner_from_git(kit: Kit, project: Path) -> None:
    """Without `--owner`, `spezi new` takes the login of `git config <forge>.user` (spec 000223)."""
    (project / "src").mkdir()
    git(project, "config", "--local", "github.user", "octo", env=kit.env)
    result = kit.run(project, "new", "F", "app/login", "sign-in", "Sign in", "--scope", "src")
    path = project / "specs/requirements/functional/app/login/000001_sign-in.md"
    assert result.code == 0, result.out + result.err
    assert "owner: octo\n" in path.read_text(encoding="utf-8")


def test_new_takes_spezi_user_without_forge(kit: Kit, project: Path) -> None:
    """Without `forge`, `spezi new` takes the login of `git config spezi.user` (spec 000223)."""
    (project / "src").mkdir()
    path = project / "spezi.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace('forge = "github"\n', "").replace("ci = true", "ci = false"), encoding="utf-8"
    )
    git(project, "config", "--local", "github.user", "other", env=kit.env)
    git(project, "config", "--local", "spezi.user", "octo", env=kit.env)
    result = kit.run(project, "new", "F", "app/login", "sign-in", "Sign in", "--scope", "src")
    path = project / "specs/requirements/functional/app/login/000001_sign-in.md"
    assert result.code == 0, result.out + result.err
    assert "owner: octo\n" in path.read_text(encoding="utf-8")


def test_new_stops_without_an_owner(kit: Kit, project: Path) -> None:
    """Without `--owner` and without a login in git, `spezi new` stops and writes no file."""
    (project / "src").mkdir()
    result = kit.run(project, "new", "F", "app/login", "sign-in", "Sign in", "--scope", "src")
    assert result.code == 1
    assert "no owner" in result.out + result.err
    assert not (project / "specs/requirements/functional").exists()


def test_new_skips_the_number_of_a_file_that_is_no_valid_spec(kit: Kit, project: Path) -> None:
    """A file with a number but without valid front matter still holds its number (spec 000220)."""
    (project / "src").mkdir()
    broken = project / "specs/requirements/functional/app/x/000007_broken.md"
    broken.parent.mkdir(parents=True)
    broken.write_text("no front matter\n", encoding="utf-8")
    code, out, err = _new(kit, project, "F", "app/x", "next", "Next", "--scope", "src")
    assert code == 0, out + err
    assert (project / "specs/requirements/functional/app/x/000008_next.md").is_file()


def test_new_quotes_a_title_that_yaml_reads_differently(kit: Kit, project: Path) -> None:
    """A title like `Foo: bar`, `- x`, `#x` or `[x]` reads back as the same title (spec 000221)."""
    (project / "src").mkdir()
    titles = ("Foo: bar", "- x", "& x", "#x", "[x]", "123", 'say "hi"', "Plain title")
    for number, title in enumerate(titles, start=1):
        code, out, err = _new(kit, project, "F", "app/x", f"t{number}", title, "--scope", "src")
        assert code == 0, out + err
        path = project / f"specs/requirements/functional/app/x/{number:06d}_t{number}.md"
        parsed = parse_front_matter(path.read_text(encoding="utf-8"))
        assert parsed is not None
        assert parsed[0]["title"] == title
    last = project / f"specs/requirements/functional/app/x/{len(titles):06d}_t{len(titles)}.md"
    assert "title: Plain title\n" in last.read_text(encoding="utf-8")
