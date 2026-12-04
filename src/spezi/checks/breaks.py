"""Find a line break inside a sentence of a Markdown file (spec 000405)."""

from __future__ import annotations

import re

from spezi.specs.refs import prose

_END = re.compile(r"[.!?:][)\]\"'*_]*$")
"""The end of a sentence, also when a bracket, a quote or `*` closes it."""

_OTHER = re.compile(r"^(?:#|\||<|>)")
"""The start of a heading, a table row, an HTML line or a quote."""

_ITEM = re.compile(r"^(?:[-*+]|[0-9]+[.)])(?:\s|$)")
"""The start of a list item, also of an item that holds only inline code."""


def _text(line: str) -> bool:
    """Return True for a line of text, which is no heading, no table row and no HTML line.

    Args:
        line: The line without the spaces at its start and its end.

    Returns:
        True for a line of text.
    """
    return bool(line) and not _OTHER.match(line)


def _broken(line: str, following: str) -> bool:
    """Return True when a line of text stops inside a sentence and the next line continues it.

    Args:
        line: The line.
        following: The next line.

    Returns:
        True for a line break inside a sentence.
    """
    here = line.strip()
    there = following.strip()
    return _text(here) and _text(there) and not _ITEM.match(there) and not _END.search(here)


def breaks(text: str, rel: str = "") -> tuple[int, ...]:
    """Return the number of each line that stops inside a sentence.

    Args:
        text: The text of a Markdown file.
        rel: The path of the file below the root of the project.

    Returns:
        The line numbers, from 1. The front matter, code and the tables that `spezi` writes do
        not count.
    """
    lines = prose(text, rel).splitlines()
    return tuple(
        number
        for number, (line, following) in enumerate(zip(lines, lines[1:], strict=False), start=1)
        if _broken(line, following)
    )
