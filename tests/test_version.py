"""Tests of the version of the package (spec 000207, spec 000208)."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
from conftest import Kit

from spezi import version
from spezi.version import package_version


def test_the_command_gives_its_version(tmp_path: Path, kit: Kit) -> None:
    """`spezi --version` gives the name and the version of the package."""
    result = kit.run(tmp_path, "--version")
    assert result.code == 0
    assert result.out.strip() == f"spezi {package_version()}"


def test_the_version_is_0_0_0_without_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without metadata of the package, the version is 0.0.0."""

    def missing(name: str) -> str:
        """Fail as for a package that is not installed.

        Args:
            name: The name of the package.

        Raises:
            PackageNotFoundError: Always.
        """
        raise PackageNotFoundError(name)

    monkeypatch.setattr(version, "version", missing)
    assert package_version() == "0.0.0"
