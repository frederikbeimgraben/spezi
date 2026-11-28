"""Tests of migration 7, the references in the form `(spec ...)` (spec 000017, 000081)."""

from __future__ import annotations

from spezi.migrations.m0007_spec_references import _code, _markdown


def test_the_migration_writes_the_code() -> None:
    """A section sign, a list and a range in the code become `(spec ...)`."""
    assert _code("# See §000017.") == "# See (spec 000017)."
    assert _code("(§000088, §000089)") == "(spec 000088, 000089)"
    assert _code("(§000070 to §000072)") == "(spec 000070, 000071, 000072)"


def test_the_migration_writes_the_markdown() -> None:
    """A bare number and a list become `(spec ...)`; the heading, code and front matter stay."""
    text = (
        '---\nid: "000100"\n---\n\n# Rule 000100\n\n'
        "The kind folders of 000004 (000048, 000082). See `000017`.\n"
    )
    assert _markdown(text, "specs/a/b/000100_x.md") == (
        '---\nid: "000100"\n---\n\n# Rule 000100\n\n'
        "The kind folders of (spec 000004) (spec 000048, 000082). See `000017`.\n"
    )


def test_the_migration_changes_nothing_twice() -> None:
    """A second run of the migration changes nothing."""
    text = "See 000004 and (000048).\n"
    once = _markdown(text, "README.md")
    assert _markdown(once, "README.md") == once
    assert _code(_code("# §000017")) == "# (spec 000017)"
