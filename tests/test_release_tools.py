"""Tests for the release helper script used by the release workflow."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "release_tools.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("release_tools", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["release_tools"] = module
    spec.loader.exec_module(module)
    return module


rt = _load()

CHANGELOG = """\
# Changelog

## [Unreleased]

### Added
- Something upcoming.

## [1.2.0] - 2026-01-02

### Added
- Shiny feature.

### Fixed
- Annoying bug.

## [1.1.0-rc.1] - 2025-12-01

### Added
- Release candidate.

## [1.0.0] - 2025-11-01

## [0.9.0] - 2025-10-01

### Added
- Older.

[Unreleased]: https://example.invalid/compare/v1.2.0...HEAD
[1.2.0]: https://example.invalid/compare/v1.1.0...v1.2.0
"""


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("v1.2.3", ("1.2.3", False)),
        ("v0.1.0", ("0.1.0", False)),
        ("v1.0.0-rc.1", ("1.0.0rc1", True)),
        ("v2.0.0-beta.4", ("2.0.0b4", True)),
        ("v2.0.0-alpha.10", ("2.0.0a10", True)),
    ],
)
def test_tag_to_pep440(tag: str, expected: tuple[str, bool]) -> None:
    assert rt.tag_to_pep440(tag) == expected


@pytest.mark.parametrize("tag", ["1.2.3", "v1.2", "v1.2.3.4", "v1.2.3-rc1", "v1.2.3-foo.1", "main"])
def test_invalid_tags_are_rejected(tag: str) -> None:
    with pytest.raises(rt.ReleaseError):
        rt.tag_to_pep440(tag)


def test_changelog_section_extracts_only_the_requested_version() -> None:
    body = rt.changelog_section(CHANGELOG, "1.2.0")
    assert "Shiny feature." in body
    assert "Annoying bug." in body
    assert "Release candidate." not in body
    assert "https://example.invalid" not in body


def test_changelog_section_handles_prerelease_headings() -> None:
    assert "Release candidate." in rt.changelog_section(CHANGELOG, "1.1.0-rc.1")


def test_missing_changelog_section_fails() -> None:
    with pytest.raises(rt.ReleaseError, match=r"no '## \[9\.9\.9\]' section"):
        rt.changelog_section(CHANGELOG, "9.9.9")


def test_empty_changelog_section_fails() -> None:
    with pytest.raises(rt.ReleaseError, match="empty"):
        rt.changelog_section(CHANGELOG, "1.0.0")


def _project(tmp_path: Path, version: str) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "x"\nversion = "{version}"\n', encoding="utf-8"
    )
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    return tmp_path


def test_check_passes_when_everything_agrees(tmp_path: Path) -> None:
    assert rt.check("v1.2.0", _project(tmp_path, "1.2.0")) == ("1.2.0", False)


def test_check_prerelease(tmp_path: Path) -> None:
    assert rt.check("v1.1.0-rc.1", _project(tmp_path, "1.1.0rc1")) == ("1.1.0-rc.1", True)


def test_check_fails_on_version_mismatch(tmp_path: Path) -> None:
    with pytest.raises(rt.ReleaseError, match=r"pyproject\.toml declares 1\.1\.0"):
        rt.check("v1.2.0", _project(tmp_path, "1.1.0"))


def test_main_writes_notes_and_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _project(tmp_path, "1.2.0")
    output = root / "gh_output"
    monkeypatch.chdir(root)
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))

    assert rt.main(["release_tools.py", "check", "v1.2.0"]) == 0
    assert output.read_text(encoding="utf-8").splitlines() == ["version=1.2.0", "prerelease=false"]

    notes = root / "notes.md"
    assert rt.main(["release_tools.py", "notes", "v1.2.0", str(notes)]) == 0
    assert "Shiny feature." in notes.read_text(encoding="utf-8")
    assert "OK: v1.2.0" in capsys.readouterr().out


def test_main_reports_errors_and_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(_project(tmp_path, "1.2.0"))
    assert rt.main(["release_tools.py", "check", "v9.9.9"]) == 1
    assert "::error::" in capsys.readouterr().err
    assert rt.main(["release_tools.py"]) == 2
