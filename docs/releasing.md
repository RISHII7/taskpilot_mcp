# Releasing

How a release is made, what the automation checks and publishes, and how to confirm it worked.
Releases are maintainer-only and are driven by a **tag**. The workflow is
[`release.yml`](../.github/workflows/release.yml); the checks live in
[`.github/scripts/release_tools.py`](../.github/scripts/release_tools.py) (which has its own tests).

## Contents

- [Versioning](#versioning)
- [The release at a glance](#the-release-at-a-glance)
- [Step by step](#step-by-step)
- [What the workflow verifies](#what-the-workflow-verifies)
- [What the workflow publishes](#what-the-workflow-publishes)
- [Checking a release](#checking-a-release)
- [Pre-releases](#pre-releases)
- [PyPI: one-time set-up](#pypi-one-time-set-up)
- [Hotfixes and mistakes](#hotfixes-and-mistakes)
- [Worked example: v0.1.0](#worked-example-v010)

## Versioning

[Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`. While the project is `0.x`, minor
versions may contain breaking changes; they are always called out in the changelog (**BREAKING:**).

The single source of truth for the version is `version` in [`pyproject.toml`](../pyproject.toml).
The git tag is `v` plus that version (`v0.1.0`).

The [changelog](../CHANGELOG.md) follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/):
every PR adds its entry under `## [Unreleased]`, and a release moves them into a dated section.

## The release at a glance

![Sequence diagram: The release at a glance](images/releasing-the-release-at-a-glance.png)

## Step by step

1. **Prepare the release on `dev`.** Open a PR into `dev` that
   - sets `version` in `pyproject.toml` (skip if it is already right);
   - moves the `[Unreleased]` entries into a new `## [X.Y.Z] - YYYY-MM-DD` section, and leaves an
     empty `## [Unreleased]` above it;
   - updates the compare links at the bottom of `CHANGELOG.md`: `[Unreleased]` should compare the
     new tag with `dev`, and `[X.Y.Z]` should point at the release.

   Check it with the same tool the workflow uses:

   ```bash
   uv run --no-project python .github/scripts/release_tools.py check vX.Y.Z
   uv run --no-project python .github/scripts/release_tools.py notes vX.Y.Z notes.md
   ```

   Merge it once green.

2. **Release PR from `dev` to `main`**, titled `chore(release): vX.Y.Z`, merged with a **merge
   commit** once all checks are green.

3. **Tag the merge commit on `main`** and push the tag:

   ```bash
   git fetch origin
   git tag -a vX.Y.Z <merge-commit-sha-on-main> -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```

   (Or `git switch main && git pull` and tag `HEAD`.) Use an **annotated** tag.

4. **Watch the workflow.** It runs by itself; see below. Confirm the result with
   [Checking a release](#checking-a-release).

5. **Close the release issue** with a comment linking the release, the PRs and the commits.

## What the workflow verifies

The first job refuses to release if any of these is wrong, **before** anything is published:

| Check | Fails when |
| --- | --- |
| Tag format | The tag is not `vMAJOR.MINOR.PATCH`, optionally followed by `-alpha.N`, `-beta.N` or `-rc.N` |
| Version agreement | `pyproject.toml` does not declare the version the tag implies (the pre-release form is the PEP 440 spelling, `X.Y.ZrcN`) |
| Changelog section | `CHANGELOG.md` has no `## [X.Y.Z]` section, or it is empty |
| Branch | A **stable** tag is not on a commit that is part of `main`. (A pre-release tag may also be on `dev`) |

Then it extracts the changelog section as the **release notes**.

## What the workflow publishes

![Flowchart: What the workflow publishes](images/releasing-what-the-workflow-publishes.png)

| Job | Result |
| --- | --- |
| **Verify** | The checks above, plus the release notes from the changelog |
| **Build** | `taskpilot_mcp-X.Y.Z-py3-none-any.whl`, `taskpilot_mcp-X.Y.Z.tar.gz`, a **CycloneDX SBOM** (`sbom.cdx.json`), and signed **build-provenance attestations** for them |
| **Create GitHub Release** | A release titled `TaskPilot MCP vX.Y.Z` whose body is your changelog section followed by GitHub's generated "What's Changed", with the wheel, the sdist and the SBOM attached. Marked a pre-release for pre-release tags |
| **Publish container image** | `ghcr.io/rishii7/taskpilot_mcp` for `linux/amd64` and `linux/arm64`, tagged `X.Y.Z` and `X.Y` (and `latest` for stable releases; the bare major tag is withheld while `0.x`), with provenance and an SBOM, and an attestation ([Docker](docker.md#the-published-image)) |
| **Publish to PyPI** | **Skipped unless enabled** (next sections) |

## Checking a release

```bash
gh run list --workflow release.yml --limit 3          # find the run
gh run view <run-id> --json conclusion,jobs --jq '.conclusion, (.jobs[] | "\(.conclusion)  \(.name)")'
gh release view vX.Y.Z                                  # the release and its assets
gh release download vX.Y.Z -p '*.whl' && gh attestation verify ./*.whl --repo RISHII7/taskpilot_mcp
docker pull ghcr.io/rishii7/taskpilot_mcp:X.Y.Z         # the image (if the package is public)
```

A healthy run shows `success` for verify, build, the GitHub Release and the image, and `skipped`
for PyPI until it is enabled.

## Pre-releases

For a trial release use `vX.Y.Z-rc.N` (or `-alpha.N`, `-beta.N`) and set the PEP 440 form in
`pyproject.toml`: `X.Y.ZrcN`. A pre-release:

- may be tagged on `dev`;
- is marked as a pre-release on GitHub;
- does not move `latest` on the image.

## PyPI: one-time set-up

The package is **not published to PyPI yet**. Publishing uses PyPI
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API token is stored anywhere:

1. On PyPI, add a **pending publisher** for the project `taskpilot-mcp`: owner `RISHII7`,
   repository `taskpilot_mcp`, workflow `release.yml`, environment `pypi`.
2. In the repository settings, set the Actions **variable** `PUBLISH_TO_PYPI` to `true`.
3. The next release tag will publish the already-built distributions.

Until then, the PyPI job is skipped, and users install from a clone.

## Hotfixes and mistakes

- **A bug in a release:** fix it on a branch from `dev`, release a new PATCH version through the
  same steps. (Branching a hotfix from `main` is possible, but the fix must also reach `dev`.)
- **Never move or reuse a tag.** Release tags are protected for exactly this reason. Publish a new
  version instead.
- **A release that should not have happened:** mark the GitHub Release as a pre-release or edit its
  notes to say so, and release a corrected version. If it went to PyPI, *yank* it rather than
  deleting it.
- **A workflow job failed after the tag was pushed:** read the log, fix the cause on `dev`, and
  release the next version; the same tag cannot be re-run against different code.

## Worked example: v0.1.0

The first release, as it actually happened:

| Step | What |
| --- | --- |
| Prepare | PR #33 `chore(release): prepare v0.1.0` cut the `## [0.1.0] - 2026-12-07` changelog section (`pyproject.toml` already said `0.1.0`) |
| Release PR | PR #31 `chore(release): v0.1.0` merged `dev` into `main`, 54 commits, as merge commit `1f17ef2` |
| Tag | Annotated tag `v0.1.0` pushed on `1f17ef2` |
| Workflow | verify, build, GitHub Release and GHCR image succeeded; PyPI skipped |
| Assets | `taskpilot_mcp-0.1.0-py3-none-any.whl`, `taskpilot_mcp-0.1.0.tar.gz`, `sbom.cdx.json` |
