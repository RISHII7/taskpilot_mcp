# Contributing to TaskPilot MCP

Thank you for taking the time to contribute! This guide explains how the project is run,
how to set up a development environment, and exactly what a change needs to be merged.

By participating you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md). By
contributing you agree that your contributions are licensed under the
[Apache License 2.0](LICENSE).

## Table of contents

- [Ways to contribute](#ways-to-contribute)
- [Development setup](#development-setup)
- [Project workflow at a glance](#project-workflow-at-a-glance)
- [Branching model](#branching-model)
- [Commit messages](#commit-messages)
- [Pull requests](#pull-requests)
- [Merge policy](#merge-policy)
- [Quality gates](#quality-gates)
- [Changelog](#changelog)
- [Issues and labels](#issues-and-labels)
- [Releasing](#releasing)
- [Security](#security)

## Ways to contribute

- **Report a bug** or **request a feature** using the
  [issue templates](https://github.com/RISHII7/taskpilot_mcp/issues/new/choose).
- **Ask or answer questions** in [Discussions](https://github.com/RISHII7/taskpilot_mcp/discussions).
- **Improve the docs** or add examples.
- **Fix a bug or build a feature**. Look for
  [`good first issue`](https://github.com/RISHII7/taskpilot_mcp/labels/good%20first%20issue) and
  [`help wanted`](https://github.com/RISHII7/taskpilot_mcp/labels/help%20wanted).

For anything larger than a small fix, **open an issue first** so we can agree on the approach
before you invest time.

## Development setup

Requirements: [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer (uv can install Python for you).

```bash
git clone https://github.com/RISHII7/taskpilot_mcp.git
cd taskpilot_mcp
git switch dev                      # integration branch; branch from here

cp .env.example .env                # then fill in your own values; .env is git-ignored
uv sync --all-groups                # create .venv and install runtime + dev dependencies
uv run pre-commit install --install-hooks
```

Everyday commands:

```bash
uv run pytest --cov                 # tests with coverage (floor: 80%)
uv run ruff check .                 # lint
uv run ruff format .                # format
uv run mypy                         # strict type-check
uv run pre-commit run --all-files   # everything the commit hooks run
uv build                            # build sdist + wheel
docker build -t taskpilot-mcp .     # build the container image
```

## Project workflow at a glance

```
feature/* ─┐
fix/*      ├─► PR ─► dev ─► (release PR) ─► main ─► tag vX.Y.Z ─► GitHub Release, PyPI, GHCR
chore/*   ─┘
```

## Branching model

| Branch                                   | Purpose                                                        | Who can push          |
| ---------------------------------------- | -------------------------------------------------------------- | --------------------- |
| `main`                                   | Released code only. Every release is tagged here.              | Release PRs only      |
| `dev`                                    | Integration branch. All work lands here first.                 | Pull requests only    |
| `feat/*` `fix/*` `docs/*` `chore/*` `ci/*` `build/*` `refactor/*` `test/*` | Short-lived work branches, created from `dev`. | The author |

Name branches `<type>/<short-kebab-description>`, for example `feat/task-priority-tool`.
Branches are **kept after merging**; they are never deleted automatically.

Both `main` and `dev` are protected by repository rulesets: no direct pushes, no force-pushes,
no deletion, required pull requests and required status checks.

## Commit messages

We follow [Conventional Commits](https://www.conventionalcommits.org/). Because we do **not**
squash (see [Merge policy](#merge-policy)), every commit on your branch ends up in the
project history, so write each one as if it will be read in a year.

```
<type>(optional scope): <imperative, lower-case summary, max 72 chars>

<body: what and why, wrapped at ~72 columns>

<footer: Fixes #123, BREAKING CHANGE: ..., Co-authored-by: ...>
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`,
`chore`, `revert`. Append `!` (or a `BREAKING CHANGE:` footer) for breaking changes.

Make small, **atomic** commits: each should build, pass tests and do one thing. A `commit-msg`
pre-commit hook checks the format locally.

## Pull requests

1. Branch from `dev` and keep the PR focused on one thing.
2. Make sure the [quality gates](#quality-gates) pass locally.
3. Add or update tests and docs.
4. Add a [changelog](#changelog) entry (or explain why none is needed).
5. Open the PR **against `dev`** and fill in the template. The **PR title must be a Conventional
   Commit** (it is checked automatically).
6. Link the issue (`Fixes #123`). Keep the PR up to date with `dev` by merging `dev` into your
   branch.
7. Respond to review feedback with new commits (no force-pushes while under review).

Draft PRs are welcome for early feedback.

## Merge policy

- Pull requests are merged with a **merge commit**.
- **Squash merging and rebase merging are disabled** for this repository so that every commit,
  with its message, is preserved.
- **Branches are not deleted** after merge.
- Required before merge: all required checks green (**CI success**, CodeQL, dependency review,
  PR hygiene) and, once there is more than one maintainer, at least one approving review.

## Quality gates

Every PR runs these in CI (and most run locally via pre-commit):

| Gate                    | Tooling                                                           |
| ----------------------- | ----------------------------------------------------------------- |
| Lint & format           | `ruff check`, `ruff format --check`                               |
| Types                   | `mypy --strict`                                                   |
| Tests                   | `pytest` on Python 3.12 and 3.13 × Linux, Windows (required), plus advisory macOS; ≥ 80% coverage |
| Packaging               | `uv build`, `twine check --strict`, clean-install smoke test      |
| Container               | Docker build + smoke test, non-root assertion                     |
| Static analysis         | CodeQL (Python, GitHub Actions)                                   |
| Supply chain            | dependency review, `pip-audit`, `zizmor`, OpenSSF Scorecard       |
| Hygiene                 | Conventional Commit PR title, CHANGELOG entry                     |

## Changelog

We keep a hand-written [CHANGELOG.md](CHANGELOG.md) following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/).

- Add your entry under `## [Unreleased]` in the right subsection: `Added`, `Changed`,
  `Deprecated`, `Removed`, `Fixed` or `Security`.
- Write for **users**, not for developers: describe the effect, link the PR or issue, and
  call out anything breaking.
- Style: one bullet per change, starting with a **bold topic** and a colon, then a short
  sentence. Put detail in nested bullets (function names in backticks). Keep each line under
  100 characters.
- Link PRs and issues with reference links, `([#12])`, and add the definition
  `[#12]: https://github.com/RISHII7/taskpilot_mcp/pull/12` in the link block at the very
  bottom of the file (use `/issues/12` for issues).
- Mark breaking changes with a leading **BREAKING:** and describe the migration.
- Changes with no user-facing effect (CI-only, refactors, tests) take the **`skip-changelog`**
  label instead.
- The release workflow publishes the matching changelog section as the release notes, so an
  empty or missing section blocks a release.

## Issues and labels

Labels are defined as code in [`.github/labels.yml`](.github/labels.yml). Families:

- `type: …`: bug, feature, docs, refactor, performance, test, chore, ci, security, breaking
- `priority: P0 … P3`
- `status: …`: needs-triage, needs-info, confirmed, blocked, in-progress, stale
- `area: …`: server, tools, agent, config, packaging, docker, ci, docs

New issues start as `status: needs-triage`. Inactive issues and PRs are marked and eventually
closed by the stale bot; `confirmed`, `blocked`, high-priority and security items are exempt.

## Releasing

Releases are maintainers-only and fully automated from a tag. See
[`.github/workflows/release.yml`](.github/workflows/release.yml).

1. Open a PR into `dev` that sets the version in `pyproject.toml` and moves the
   `[Unreleased]` changelog entries into a new `## [X.Y.Z] - YYYY-MM-DD` section
   (and updates the compare links at the bottom).
2. Open a **release PR from `dev` to `main`** titled `chore(release): vX.Y.Z` and merge it with a
   merge commit once green.
3. Tag the merge commit on `main` and push the tag:
   ```bash
   git switch main && git pull
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```
   Pre-releases use `vX.Y.Z-rc.N` (also `-alpha.N`, `-beta.N`); the version in `pyproject.toml`
   must be the PEP 440 form (`X.Y.ZrcN`).
4. The workflow verifies the tag, builds the artifacts, attaches an SBOM and signed provenance,
   creates the GitHub Release, publishes the container image to GHCR and, if enabled, the
   package to PyPI.

**Versioning:** [SemVer](https://semver.org/). While on `0.x`, minor versions may contain
breaking changes (always called out in the changelog).

### One-time PyPI setup

Publishing uses [PyPI trusted publishing](https://docs.pypi.org/trusted-publishers/), so no API
token is stored anywhere.

1. On PyPI, add a **pending publisher** for project `taskpilot-mcp`: owner `RISHII7`,
   repository `taskpilot_mcp`, workflow `release.yml`, environment `pypi`.
2. In the GitHub repository settings, set the Actions **variable** `PUBLISH_TO_PYPI` to `true`.

## Security

Never report vulnerabilities in public issues. Follow [SECURITY.md](SECURITY.md).

---

Questions? Ask in [Discussions](https://github.com/RISHII7/taskpilot_mcp/discussions). Thank you
for contributing!
