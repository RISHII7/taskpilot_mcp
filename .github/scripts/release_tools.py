"""Release helpers used by ``.github/workflows/release.yml``.

Usage::

    python .github/scripts/release_tools.py check vX.Y.Z[-rc.N]
    python .github/scripts/release_tools.py notes vX.Y.Z[-rc.N] OUTPUT_FILE

``check`` validates the pushed tag against ``pyproject.toml`` and ``CHANGELOG.md``
and exports ``version`` and ``prerelease`` to ``$GITHUB_OUTPUT``. ``notes`` writes
the matching CHANGELOG section to a file for use as the GitHub Release body.

Tags are SemVer with an optional ``-alpha.N`` / ``-beta.N`` / ``-rc.N`` suffix. The
equivalent PEP 440 version (``1.0.0rc1``) must be what ``pyproject.toml`` declares.
"""

from __future__ import annotations

import os
import re
import sys
import tomllib
from pathlib import Path

TAG_PATTERN = re.compile(r"^v(?P<core>\d+\.\d+\.\d+)(?:-(?P<pre>(?:alpha|beta|rc)\.\d+))?$")
_PEP440_LABEL = {"alpha": "a", "beta": "b", "rc": "rc"}


class ReleaseError(Exception):
    """A release precondition was not met."""


def tag_to_pep440(tag: str) -> tuple[str, bool]:
    """Return ``(pep440_version, is_prerelease)`` for a release tag."""
    match = TAG_PATTERN.match(tag)
    if match is None:
        msg = f"Tag {tag!r} is not a valid release tag (expected vX.Y.Z or vX.Y.Z-rc.N)."
        raise ReleaseError(msg)
    core, pre = match["core"], match["pre"]
    if pre is None:
        return core, False
    label, number = pre.split(".")
    return f"{core}{_PEP440_LABEL[label]}{number}", True


def project_version(pyproject: Path) -> str:
    with pyproject.open("rb") as handle:
        return str(tomllib.load(handle)["project"]["version"])


def changelog_section(changelog: str, version: str) -> str:
    """Return the body of the ``## [version]`` section, or raise if absent or empty."""
    heading = re.compile(rf"^## \[{re.escape(version)}\](?:\s.*)?$", re.MULTILINE)
    start = heading.search(changelog)
    if start is None:
        msg = f"CHANGELOG.md has no '## [{version}]' section."
        raise ReleaseError(msg)
    rest = changelog[start.end() :]
    following = re.search(r"^## \[|^\[[^\]]+\]: ", rest, re.MULTILINE)
    body = (rest[: following.start()] if following else rest).strip()
    if not body:
        msg = f"The '## [{version}]' section of CHANGELOG.md is empty."
        raise ReleaseError(msg)
    return body


def check(tag: str, root: Path) -> tuple[str, bool]:
    pep440, prerelease = tag_to_pep440(tag)
    declared = project_version(root / "pyproject.toml")
    if declared != pep440:
        msg = f"Tag {tag} implies version {pep440} but pyproject.toml declares {declared}."
        raise ReleaseError(msg)
    changelog_section((root / "CHANGELOG.md").read_text(encoding="utf-8"), tag.removeprefix("v"))
    return tag.removeprefix("v"), prerelease


def _export(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with Path(target).open("a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")


def main(argv: list[str]) -> int:
    root = Path.cwd()
    try:
        if len(argv) == 3 and argv[1] == "check":
            version, prerelease = check(argv[2], root)
            _export("version", version)
            _export("prerelease", str(prerelease).lower())
            sys.stdout.write(f"OK: {argv[2]} (version {version}, prerelease={prerelease})\n")
            return 0
        if len(argv) == 4 and argv[1] == "notes":
            body = changelog_section(
                (root / "CHANGELOG.md").read_text(encoding="utf-8"), argv[2].removeprefix("v")
            )
            Path(argv[3]).write_text(body + "\n", encoding="utf-8", newline="\n")
            sys.stdout.write(f"Wrote release notes to {argv[3]}\n")
            return 0
    except ReleaseError as error:
        sys.stderr.write(f"::error::{error}\n")
        return 1
    sys.stderr.write(__doc__ or "")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
