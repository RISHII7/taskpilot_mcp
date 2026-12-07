"""Smoke tests: the package imports and exposes the console-script entry point."""

from importlib import metadata

import taskpilot_mcp
from taskpilot_mcp import cli


def test_package_imports() -> None:
    assert taskpilot_mcp.__doc__


def test_the_entry_point_is_callable() -> None:
    assert callable(cli.main)


def test_distribution_metadata() -> None:
    dist = metadata.metadata("taskpilot-mcp")
    assert dist["Name"] == "taskpilot-mcp"
    assert dist["License-Expression"] == "Apache-2.0"
