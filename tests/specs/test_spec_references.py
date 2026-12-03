"""Tests of the references to rules (spec 000017)."""

from __future__ import annotations

from spezi.specs.project import without_ref
from spezi.specs.refs import (
    bad_references,
    bare_numbers,
    items,
    kit_form,
    old_references,
    prose,
    references,
)


def test_a_list_gives_each_item() -> None:
    """Each item of a list is one reference, with its place in the text."""
    text = "See (spec 000088, github.com/o/r:000012)."
    assert [(i.text, text[i.start : i.end]) for i in items(text)] == [
        ("000088", "000088"),
        ("github.com/o/r:000012", "github.com/o/r:000012"),
    ]
    assert list(references(text)) == ["000088", "github.com/o/r:000012"]


def test_a_range_and_a_long_form_are_bad() -> None:
    """A range and a long form are no short forms; a placeholder is no reference."""
    text = "(spec 000070 to 000073) (spec C/specs/format/000012) (spec <number>)"
    assert list(bad_references(text)) == ["(spec 000070 to 000073)", "(spec C/specs/format/000012)"]


def test_the_prose_has_no_code_and_no_front_matter() -> None:
    """A bare number in the front matter, in backticks or in a code block is no error."""
    text = '---\nid: "000017"\n---\n\nSee `000018`.\n\n```\n000019\n```\n\nSee 000020.\n'
    assert list(bare_numbers(prose(text))) == ["000020"]
    assert list(old_references("See §000021.")) == ["000021"]


def test_a_text_of_the_kit_gets_the_foreign_form() -> None:
    """In a project, a text of the kit names a rule of the kit with the foreign form."""
    text = "See (spec 000017, github.com/o/r:000012) and (spec <ref>)."
    assert kit_form(text) == (
        "See (spec github.com/frederikbeimgraben/spezi:000017, github.com/o/r:000012)"
        " and (spec <ref>)."
    )
    assert kit_form(kit_form(text)) == kit_form(text)


def test_a_reference_at_a_ref_is_a_short_form() -> None:
    """A reference can name a rule at a tag, a branch or a commit (spec 000047)."""
    text = "(spec @v0.1.0:000012, github.com/o/r@feature/x:000013, @1a2b3c4:000014)"
    assert list(references(text)) == [
        "@v0.1.0:000012",
        "github.com/o/r@feature/x:000013",
        "@1a2b3c4:000014",
    ]
    assert not list(bad_references(text))
    assert without_ref("github.com/o/r@main:000013") == ("github.com/o/r:000013", "main")
    assert without_ref("@v1:000012") == ("000012", "v1")
    assert without_ref("000012") == ("000012", None)
    assert kit_form("(spec @v1:000012)") == "(spec github.com/frederikbeimgraben/spezi@v1:000012)"
