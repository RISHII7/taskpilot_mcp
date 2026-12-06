"""Smoke tests: the package imports and exposes the console-script entry point."""

from importlib import metadata

import pytest

import taskpilot_mcp


def test_package_exposes_main() -> None:
    assert callable(taskpilot_mcp.main)


def test_main_runs(capsys: pytest.CaptureFixture[str]) -> None:
    taskpilot_mcp.main()
    assert "taskpilot-mcp" in capsys.readouterr().out


def test_distribution_metadata() -> None:
    dist = metadata.metadata("taskpilot-mcp")
    assert dist["Name"] == "taskpilot-mcp"
    assert dist["License-Expression"] == "Apache-2.0"
