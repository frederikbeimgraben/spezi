"""Tests of migration 7, the references in the form `(spec ...)` (spec 000017, 000081)."""

from __future__ import annotations

from spezi.setup.migrations.m0007_spec_references import (
    code_references,
    converted,
    markdown_references,
    skill_references,
)

KNOWN = frozenset({"000004", "000048", "000082", "000100"})


def test_the_migration_writes_the_code() -> None:
    """A section sign, a list and a range in the code become `(spec ...)`."""
    assert code_references("# See §000017.") == "# See (spec 000017)."
    assert code_references("(§000088, §000089)") == "(spec 000088, 000089)"
    assert code_references("(§000070 to §000072)") == "(spec 000070, 000071, 000072)"


def test_the_migration_writes_the_markdown() -> None:
    """A bare number and a list become `(spec ...)`; the heading, code and front matter stay."""
    text = (
        '---\nid: "000100"\n---\n\n# Rule 000100\n\n'
        "The kind folders of 000004 (000048, 000082). See `000017`.\n"
    )
    assert markdown_references(text, "specs/a/b/000100_x.md", KNOWN) == (
        '---\nid: "000100"\n---\n\n# Rule 000100\n\n'
        "The kind folders of (spec 000004) (spec 000048, 000082). See `000017`.\n"
    )


def test_the_migration_changes_nothing_twice() -> None:
    """A second run of the migration changes nothing."""
    text = "See 000004 and (000048).\n"
    once = markdown_references(text, "README.md", KNOWN)
    assert markdown_references(once, "README.md", KNOWN) == once
    assert code_references(code_references("# §000017")) == "# (spec 000017)"


def test_the_migration_keeps_a_number_of_no_rule() -> None:
    """A bare number that names no rule of the project or of a copy stays."""
    text = "Call 555123. See 000004, (000048, 999999) and (000082).\n"
    assert markdown_references(text, "README.md", KNOWN) == (
        "Call 555123. See (spec 000004), (000048, 999999) and (spec 000082).\n"
    )


def test_the_migration_keeps_a_skill_with_a_replacing_spec() -> None:
    """A skill in the form for the project keeps the spec that replaces a rule (spec 000355)."""
    kit = "github.com/frederikbeimgraben/spezi"
    old = f"See §000001 and §{kit}:000009.\n"
    assert not converted(old)
    once = skill_references((kit,), "See (spec 000001) and (spec 000009).\n", done=False)
    assert once == f"See (spec {kit}:000001) and (spec {kit}:000009).\n"
    resolved = f"See (spec 000001) and (spec {kit}:000009).\n"
    assert converted(resolved)
    assert skill_references((kit,), resolved, done=True) == resolved
