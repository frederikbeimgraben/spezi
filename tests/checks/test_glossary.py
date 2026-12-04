"""Tests of the checks of term specs and glossary specs.

The rules: spec 000409, 000411, 000412, 000413, 000414, 000415, 000416, 000417, 000418.
"""

from __future__ import annotations

from pathlib import Path

from conftest import Kit, write_rule

_TERM = """In this project, a customer must mean a person who places an order.

## Synonyms

{synonyms}

## Example

The customer places an order."""

_ORDER = """In this project, an order must mean a list of goods that a customer buys.

## Synonyms

- None

## Example

The order holds three goods."""

_GLOSSARY = """Each word of the shop must have the sense of its term spec.

## Diagram

```mermaid
{diagram}
```

## Terms

| Term | Spec |
| --- | --- |
{rows}"""

_DIAGRAM = "flowchart LR\n    c[Customer] -- places --> o[Order]"
_ROWS = "| Customer | (spec 000101) |\n| Order | (spec 000102) |"


def _shop(
    project: Path,
    *,
    synonyms: str = "- `client`",
    diagram: str = _DIAGRAM,
    rows: str = _ROWS,
    glossary: bool = True,
) -> None:
    """Write two term specs and, with `glossary`, one glossary spec.

    Args:
        project: The root of the project.
        synonyms: The list of `## Synonyms` of the first term.
        diagram: The text of the Mermaid block.
        rows: The rows of `## Terms`.
        glossary: False to write no glossary spec.
    """
    (project / "src").mkdir(exist_ok=True)
    write_rule(
        project,
        "terms/shop/people",
        "000101",
        "customer",
        "Customer",
        "term",
        _TERM.format(synonyms=synonyms),
    )
    write_rule(project, "terms/shop/goods", "000102", "order", "Order", "term", _ORDER)
    if glossary:
        write_rule(
            project,
            "glossaries/shop/words",
            "000103",
            "shop",
            "Words of the shop",
            "glossary",
            _GLOSSARY.format(diagram=diagram, rows=rows),
        )


def test_a_valid_glossary_has_no_error(kit: Kit, project: Path) -> None:
    """Two term specs and a glossary spec that lists them give no error (spec 000409, 000414)."""
    _shop(project)
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out
    assert "0 errors, 0 warnings" in result.out


def test_a_term_without_a_glossary_is_an_error(kit: Kit, project: Path) -> None:
    """A term spec in force without a glossary spec is an error (spec 000412)."""
    _shop(project, glossary=False)
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "the term 'Customer' is in no glossary spec (" in result.out


def test_a_synonym_list_without_backticks_is_an_error(kit: Kit, project: Path) -> None:
    """Each item of `## Synonyms` holds one word in backticks (spec 000411)."""
    _shop(project, synonyms="- client")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "spezi:000411)" in result.out


def test_a_synonym_in_a_spec_gives_a_warning(kit: Kit, project: Path) -> None:
    """A synonym in a different spec gives a warning, but not in a code block (spec 000413)."""
    _shop(project)
    write_rule(
        project,
        "style/code/names",
        "000104",
        "names",
        "Names are short",
        "style",
        "A name must be short, also for a Client.\n\n```text\nclient\n```",
    )
    result = kit.run(project, "install", "--raw")
    assert result.code == 0, result.out
    assert "'client' is a synonym of the term 'Customer' (" in result.out
    assert "1 warnings" in result.out


def test_an_arrow_without_a_label_is_an_error(kit: Kit, project: Path) -> None:
    """Each arrow of the glossary diagram has a label (spec 000416)."""
    _shop(project, diagram="flowchart LR\n    c[Customer] --> o[Order]")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "has no label" in result.out


def test_a_row_with_a_different_title_is_an_error(kit: Kit, project: Path) -> None:
    """The column `Term` is the title of the term spec (spec 000417)."""
    _shop(project, rows="| Client | (spec 000101) |\n| Order | (spec 000102) |")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "row 'Client' must have the title of (spec 000101)" in result.out


def test_a_node_without_a_row_is_an_error(kit: Kit, project: Path) -> None:
    """Each node of the diagram has a row, and each row a node (spec 000418)."""
    diagram = "flowchart LR\n    c[Customer] -- places --> o[Order]\n    o -- holds --> g[Goods]"
    _shop(project, diagram=diagram)
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "node 'Goods' of the diagram has no row in ## Terms (" in result.out


def test_a_glossary_diagram_must_be_a_flowchart(kit: Kit, project: Path) -> None:
    """The glossary diagram starts with `flowchart` (spec 000415)."""
    _shop(project, diagram="classDiagram\n    Customer --> Order")
    result = kit.run(project, "install", "--raw")
    assert result.code == 1
    assert "must start with flowchart" in result.out


def test_a_new_term_spec_comes_from_its_template(kit: Kit, project: Path) -> None:
    """`spezi new term` copies `TEMPLATE-term.md` to `specs/terms/` (spec 000008)."""
    (project / "src").mkdir(exist_ok=True)
    result = kit.run(
        project,
        "new",
        "T",
        "shop/people",
        "customer",
        "Customer",
        "--scope",
        "src",
        "--owner",
        "someone",
        "--raw",
    )
    assert result.code == 0, result.out + result.err
    found = next((project / "specs/terms/shop/people").glob("*_customer.md"))
    assert "## Synonyms" in found.read_text(encoding="utf-8")
