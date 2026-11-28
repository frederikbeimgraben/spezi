"""The version of the package (spec 000207)."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version


def package_version() -> str:
    """Give the version of the package.

    Returns:
        The version of `spezi-kit`, or `0.0.0` when the package has no metadata.
    """
    try:
        return version("spezi-kit")
    except PackageNotFoundError:
        return "0.0.0"
