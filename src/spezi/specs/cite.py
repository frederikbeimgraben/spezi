"""Write the rule of a message in a form that the project can read (spec 000403)."""

from __future__ import annotations

import re
from collections.abc import Iterable

from spezi.specs.project import KIT_REPO, Spec

_CITED = re.compile(r"( ?)\(([0-9]{6})\)")
_STE_FINDING = "000093"
"""The rule of the STE check of the kit, which a copy of the kit does not hold."""
_STE_RULE = "000025"
"""The rule that asks for ASD-STE100, which each copy of the kit holds."""


def kit_numbers(copied: Iterable[Spec]) -> frozenset[str]:
    """Return the numbers of the rules in the copy of the kit.

    Args:
        copied: The rules of the copies.

    Returns:
        The numbers.
    """
    return frozenset(s.number for s in copied if s.repo == KIT_REPO)


def cite(text: str, repo: str, copied: frozenset[str]) -> str:
    """Write each rule in parentheses in the form that the project can read (spec 000403).

    Args:
        text: The message.
        repo: The full name of the project from `spezi.toml`.
        copied: The numbers of the rules in the copy of the kit.

    Returns:
        The message. In the kit it does not change.
    """
    return text if repo == KIT_REPO else _CITED.sub(lambda m: _form(m, copied), text)


def _form(found: re.Match[str], copied: frozenset[str]) -> str:
    """Return the rule of one match in the short form of the kit, or nothing.

    Args:
        found: The match of ` (<number>)`.
        copied: The numbers of the rules in the copy of the kit.

    Returns:
        ` (<kit repo>:<number>)`, or an empty text when the copy does not hold the rule.
    """
    space, number = found.group(1), found.group(2)
    rule = _STE_RULE if number == _STE_FINDING else number
    return f"{space}({KIT_REPO}:{rule})" if rule in copied else ""
