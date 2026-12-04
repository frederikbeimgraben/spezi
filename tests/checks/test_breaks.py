"""Tests of the warning for a line break inside a sentence (spec 000405)."""

from __future__ import annotations

from pathlib import Path

from conftest import Kit, git

from spezi.checks.breaks import breaks


def test_a_line_break_inside_a_sentence_is_found() -> None:
    """A line that stops inside a sentence and a next line of text give the first line."""
    assert breaks("# Title\n\nA rule must\nbe short.\n") == (3,)


def test_a_sentence_on_each_line_is_no_break() -> None:
    """A line can end with `.`, `!`, `?` or `:`, also before a bracket, a quote or `*`."""
    text = "One.\nTwo!\nThree?\nFour:\nFive (spec 000001).\n**Six.**\nSeven\n"
    assert breaks(text) == ()


def test_the_exceptions_are_no_break() -> None:
    """The front matter, a heading, a table, an HTML line, code and a list item do not count."""
    text = (
        "---\ntitle: A\nkind: b\n---\n\n# A\nhead\n\n| a |\n| b |\n\n<!-- x -->\n<p>\n\n"
        "```\ncode\nmore\n```\n\nSee:\n- one\n- two\n1. three\n"
    )
    assert breaks(text) == ()


def test_a_list_item_on_two_lines_is_a_break() -> None:
    """A list item is on one line."""
    assert breaks("- A rule must\n  be short.\n- Next.\n") == (1,)


def test_a_list_item_of_only_inline_code_is_no_break() -> None:
    """A list item that holds only inline code is a list item, also after a line of text."""
    assert breaks("## Synonyms\n\n- `API key`\n- `access token`\n") == ()


def test_inline_code_at_the_end_of_a_line_is_a_break() -> None:
    """A line that ends with inline code inside a sentence is a break."""
    assert breaks("Run `spezi check`\nand fix each error.\n") == (1,)


def test_check_warns_for_a_line_break_in_a_markdown_file(kit: Kit, project: Path) -> None:
    """`spezi check` gives a warning for each line break inside a sentence (000405)."""
    (project / "docs").mkdir()
    (project / "docs/guide.md").write_text("A guide must\nbe short.\n", encoding="utf-8")
    git(project, "add", "docs/guide.md")
    result = kit.run(project, "check", "--raw")
    assert "docs/guide.md:1: warning: a line break must not stand inside a sentence" in result.out
