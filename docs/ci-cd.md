# CI/CD

The automation that guards every change: what runs, when, what is required to merge, and how the
repository is configured around it. The workflows are in
[`.github/workflows/`](../.github/workflows/).

## Contents

- [The big picture](#the-big-picture)
- [Workflows at a glance](#workflows-at-a-glance)
- [The CI workflow](#the-ci-workflow)
- [Security workflows](#security-workflows)
- [Pull request automation](#pull-request-automation)
- [Branches, rulesets and merge policy](#branches-rulesets-and-merge-policy)
- [Dependency updates](#dependency-updates)
- [Labels and release notes](#labels-and-release-notes)
- [How the workflows are hardened](#how-the-workflows-are-hardened)
- [Reproducing CI locally](#reproducing-ci-locally)
- [When CI misbehaves](#when-ci-misbehaves)

## The big picture

![Flowchart: The big picture](images/ci-cd-the-big-picture.png)

Three layers of defence, from cheapest to most thorough: **pre-commit hooks** on your machine,
**pull request checks** on GitHub, and a **tag-driven release** that re-verifies everything before
publishing.

## Workflows at a glance

| Workflow | File | Runs on | Purpose |
| --- | --- | --- | --- |
| **CI** | [`ci.yml`](../.github/workflows/ci.yml) | push and PR to `main` and `dev`; manual | Lint and types, the test matrix, package build, Docker build, and the aggregate `CI success` |
| **CodeQL** | [`codeql.yml`](../.github/workflows/codeql.yml) | push and PR; weekly (Mondays); manual | Static security analysis of Python and of the workflows |
| **Dependency review** | [`dependency-review.yml`](../.github/workflows/dependency-review.yml) | PRs | Flags vulnerable or disallowed dependencies a PR introduces |
| **Security** | [`security.yml`](../.github/workflows/security.yml) | push and PR; **daily**; manual | `pip-audit` of the locked dependencies, and `zizmor` audit of the workflows |
| **OpenSSF Scorecard** | [`scorecard.yml`](../.github/workflows/scorecard.yml) | push; weekly (Wednesdays); branch-protection changes | Supply-chain posture score |
| **PR hygiene** | [`pr-hygiene.yml`](../.github/workflows/pr-hygiene.yml) | PRs | Conventional Commit title; changelog entry required |
| **Labeler** | [`labeler.yml`](../.github/workflows/labeler.yml) | PRs | Applies `area:` and `type:` labels from the changed paths |
| **Sync labels** | [`labels.yml`](../.github/workflows/labels.yml) | push to the labels file; manual | Makes the repository's labels match `.github/labels.yml` |
| **Stale** | [`stale.yml`](../.github/workflows/stale.yml) | daily | Marks and closes inactive issues and PRs |
| **Release** | [`release.yml`](../.github/workflows/release.yml) | a `vX.Y.Z` tag | Verify, build, SBOM, provenance, GitHub Release, image ([Releasing](releasing.md)) |

## The CI workflow

![Flowchart: The CI workflow](images/ci-cd-the-ci-workflow.png)

| Job | What it does |
| --- | --- |
| **Lint & type-check** | `uv sync --all-groups`, then `ruff check`, `ruff format --check`, `mypy` (strict) |
| **Test** (matrix of 4: Python 3.12 and 3.13 on Linux and Windows) | `uv sync --all-groups`, then `pytest --cov` with the 80% coverage floor. The Ubuntu / 3.13 leg also writes a coverage summary to the run page and uploads `coverage.xml` |
| **Test (py3.13, macos-latest, advisory)** | The same tests on macOS. **Advisory:** it is not part of `CI success`, so it never blocks a merge. It runs on every pull request and push, and a red result is a signal to look, not a gate |
| **Build & verify package** | `uv build`, `twine check --strict`, installs the wheel into a **clean** environment, starts the real server from it and reads it back with `taskpilot-mcp tasks`, uploads the distributions |
| **Docker build & smoke test** | Builds the image (not pushed), starts the server in it and reads the tasks back, asserts it does not run as root ([Docker](docker.md#what-ci-checks)) |
| **CI success** | Passes only if the four required jobs above (lint, the test matrix, package, Docker) succeeded (none failed, cancelled or skipped). The advisory macOS job is not counted |

Why a separate **`CI success`** job: branch protection requires **this one check** instead of
listing every matrix leg. The matrix can then change (a new Python, another OS) without touching
the repository rules.

Other properties:

- **`UV_LOCKED=1`**: CI fails if `uv.lock` is out of date with `pyproject.toml`.
- **One run per ref.** A new push to a PR cancels the superseded run.
- **Timeouts** on every job, so a hung runner cannot burn hours.
- **`FORCE_COLOR=1`** is set. The test suite pins its console so this does not change test output
  ([Testing](testing.md#fixtures)).

## Security workflows

| Check | Tool | Looks for |
| --- | --- | --- |
| Static analysis | **CodeQL** (Python, GitHub Actions) | Injection, unsafe patterns, and workflow weaknesses in the code |
| Dependency review | GitHub's action | A PR adding a dependency with known vulnerabilities |
| Locked-dependency audit | **pip-audit** against the PyPI advisory database | Known vulnerabilities in the exact versions in `uv.lock`; runs **daily**, so new advisories appear without any code change |
| Workflow audit | **zizmor** | Insecure patterns in GitHub Actions workflows (script injection, excess permissions, unpinned actions) |
| Supply-chain posture | **OpenSSF Scorecard** | Branch protection, pinned dependencies, token permissions and more |
| Secrets | **gitleaks** (pre-commit) and GitHub secret scanning with push protection | Keys and tokens before they reach the repository |

More on the reasoning in [Security](security.md).

## Pull request automation

| Check | Rule |
| --- | --- |
| **Conventional Commit title** | The PR title must be `type(optional scope): subject` with a type from `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`, and a subject that does **not** start with a capital letter |
| **CHANGELOG updated** | The PR must change `CHANGELOG.md`, unless it carries the `skip-changelog` label or comes from Dependabot |
| **Labels** | Applied from the changed paths (for example `docs/**` gives `area: docs`). Add `type:` labels yourself |
| **Pull request template** | Asks for the summary, type of change, what changed, how it was tested and a checklist |

The commit hooks also check the Conventional Commit format on each commit message locally
([`.pre-commit-config.yaml`](../.pre-commit-config.yaml)).

## Branches, rulesets and merge policy

![Flowchart: Branches, rulesets and merge policy](images/ci-cd-branches-rulesets-and-merge-policy.png)

| Rule | Detail |
| --- | --- |
| `main` and `dev` are protected | By repository **rulesets**: no direct pushes, no force-pushes, no deletion, a pull request is required, status checks are required |
| Required checks | Exactly these six: **CI success**, **Conventional Commit title**, **CHANGELOG updated**, **Analyze (python)**, **Analyze (actions)** (the two CodeQL jobs) and **Review dependency changes** |
| Release tags are protected | A tag ruleset on `refs/tags/v*` forbids deleting, moving or updating a release tag once it exists (creating one is allowed) |
| No bypass | None of the three rulesets has a bypass actor, so the rules apply to the owner too |
| Merge method | **Merge commit only.** Squash and rebase merging are disabled so every commit and its message is kept |
| Branches are kept | Nothing is deleted automatically after a merge |
| Local guard | The `no-commit-to-branch` pre-commit hook refuses commits on `main` and `dev` |
| Reviews | Once there is more than one maintainer, at least one approval is required ([GOVERNANCE.md](../GOVERNANCE.md)) |

## Dependency updates

[Dependabot](../.github/dependabot.yml) opens grouped pull requests **into `dev`**, weekly on
Mondays at 06:00 UTC, for GitHub Actions, the Python dependencies (uv) and the Docker base image.
A **7-day cooldown** lets a new release prove itself before it is adopted. Commit messages use the
Conventional prefixes (`ci`, `build`) and the PRs get dependency labels.

The Docker `python` base image is the exception: Dependabot ignores new Python minor and major
versions for it. The image moves only together with the CI test matrix and the `pyproject.toml`
classifiers, because locked wheels may not exist for a new Python yet (a 3.15 bump failed for that
reason) and the slim image has no compiler to build them from source.

Treat a Dependabot PR like any other: CI must be green. A failing update stays open until it is
fixed or closed.

## Labels and release notes

Labels are code: [`.github/labels.yml`](../.github/labels.yml) is the source of truth and the
**Sync labels** workflow applies it.

| Family | Values |
| --- | --- |
| `type:` | bug, feature, docs, refactor, performance, test, chore, ci, security, breaking |
| `priority:` | P0 critical, P1 high, P2 medium, P3 low |
| `status:` | needs-triage, needs-info, confirmed, blocked, in-progress, stale |
| `area:` | server, tools, agent, config, packaging, docker, ci, docs |

GitHub's generated release notes group merged PRs by label (breaking changes, security, features,
fixes, performance, refactoring, documentation, tests, dependencies, CI and maintenance), as set in
[`.github/release.yml`](../.github/release.yml). So a correct `type:` label on each PR makes the
notes accurate.

Inactive items are handled by **Stale**: issues are marked after 60 days and closed 14 days later;
PRs after 45 and 14. Items labelled `status: blocked`, `status: in-progress`, `type: security` (and
others) are exempt.

## How the workflows are hardened

- **Least privilege.** Workflows start with `permissions: {}`; each job grants itself only what it
  needs (for example `contents: read`).
- **Pinned actions.** Every third-party action is pinned to a full commit SHA, with the version in
  a comment, so a moved tag cannot change what runs.
- **No persisted credentials.** Checkouts use `persist-credentials: false`.
- **Audited.** `zizmor` runs on every workflow change.
- **Untrusted input.** Values from events (PR titles, labels) reach shell steps through
  environment variables, not by interpolating into the script.

## Reproducing CI locally

```bash
uv sync --all-groups
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest --cov
uv build && uvx twine check --strict dist/*
docker build -t taskpilot-mcp:ci . && docker run --rm taskpilot-mcp:ci
uv run pre-commit run --all-files
```

To test on another Python: `uv run --python 3.13 pytest`.

## When CI misbehaves

| Symptom | Cause and fix |
| --- | --- |
| The advisory macOS job sits **Queued** for a long time | GitHub-hosted macOS runners can be scarce. Nothing is wrong and nothing waits for it: the required checks can pass and the PR can merge without it. To get its result anyway, cancel and re-queue it: `gh run cancel <run-id>`, wait until it shows completed, then `gh run rerun <run-id> --failed` |
| Every test job fails with assertions about plain text | Output changed under `FORCE_COLOR`. Tests must not depend on colour; use the `plain_console` fixture ([Testing](testing.md#fixtures)) |
| `uv sync --locked` fails | `uv.lock` does not match `pyproject.toml`. Run `uv lock` and commit the lockfile |
| **CHANGELOG updated** fails | Add an entry under `[Unreleased]`, or use the `skip-changelog` label if it truly has no user-facing effect |
| **Conventional Commit title** fails | Start the title with a type and a lowercase subject: `docs: add the glossary` |
| The release workflow rejects a tag | See [Releasing](releasing.md#what-the-workflow-verifies) |
| A CodeQL alert on test code | Review it. A true false positive is dismissed with a reason; often a test can be reworded so the pattern disappears |
