# Changelog

All notable changes to **TaskPilot MCP** are documented in this file.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

How to maintain this file: add your entry under **Unreleased** in the right subsection
(`Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, `Security`) in the same pull request as
the change. Write for users, link the PR or issue, and flag anything breaking. At release time
the maintainer moves the entries into a dated version section. See
[CONTRIBUTING.md](CONTRIBUTING.md#changelog).

## [Unreleased]

The repository foundation and the first runtime building block (task storage). The MCP server
itself and its tools have not shipped yet; the package entry point is still the `uv init`
placeholder.

### Added

- **Task storage** ([#17](https://github.com/RISHII7/taskpilot_mcp/issues/17)): a SQLite
  persistence layer, `taskpilot_mcp.database`, built on the standard-library `sqlite3` (no new
  dependency). Tasks (`task_id`, `title`, `description`, `priority`, `status`) are stored in
  `data/tasks.db`. `init_db()` creates the directory and table and is safe to call repeatedly;
  `save_task()` inserts a task (a duplicate id raises `sqlite3.IntegrityError`);
  `update_task_status_in_db()` updates a status and returns the updated record, or an error
  dictionary for an unknown id; `get_all_tasks()` returns every task. Covered by unit tests that
  use a temporary database.
- **Project scaffold**: `src`-layout Python package `taskpilot-mcp` (Python ≥ 3.12) managed with
  [uv](https://docs.astral.sh/uv/), a committed `uv.lock`, a `taskpilot-mcp` console script, and
  a `.env.example` template. Runtime dependencies: `fastmcp`, `langchain[mcp]`,
  `langchain-openai`, `dotenv`, `uuid`, `asyncio`.
- **Packaging metadata**: SPDX license (`Apache-2.0`), license files, keywords, classifiers,
  project URLs, and a PEP 561 `py.typed` marker (#1).
- **Developer tooling** (#1): Ruff for linting and formatting, strict mypy, pytest with
  `pytest-asyncio` and branch coverage (80% floor), `pip-audit`, and a `pre-commit` configuration
  (hygiene checks, Ruff, gitleaks, mypy, Conventional Commit message check, and a guard against
  committing to `main` or `dev`).
- **Continuous integration** (#2): lint and type-check; a test matrix over Python 3.12 and 3.13 on
  Linux, macOS and Windows; package build and metadata verification with a clean-install smoke
  test; Docker build and smoke test; and a single aggregate `CI success` status check.
- **Container image** (#2): multi-stage, non-root (uid 10001) `Dockerfile` built from the locked
  dependency set, with OCI image labels.
- **Security automation** (#3): CodeQL for Python and GitHub Actions, dependency review,
  daily `pip-audit`, `zizmor` workflow auditing, and OpenSSF Scorecard.
- **Repository automation** (#3): Conventional Commit PR-title check, CHANGELOG-required check,
  path-based PR labeler, label sync from `.github/labels.yml`, stale-issue handling, and grouped
  weekly Dependabot updates for GitHub Actions, uv and Docker.
- **Release pipeline** (#4): tag-driven workflow that verifies tag, version, changelog and branch;
  builds distributions with a CycloneDX SBOM and signed provenance attestations; creates the
  GitHub Release; publishes a multi-architecture image to GHCR; and publishes to PyPI through
  trusted publishing (opt-in). Release logic is covered by unit tests.
- **Community health files**: [Code of Conduct](CODE_OF_CONDUCT.md) (Contributor Covenant 2.1),
  [contributing guide](CONTRIBUTING.md), [security policy](SECURITY.md),
  [support guide](SUPPORT.md), [governance](GOVERNANCE.md), `CODEOWNERS`, issue forms
  (bug, feature, documentation), a pull-request template, and `CITATION.cff`.
- **License**: [Apache License 2.0](LICENSE) with a [NOTICE](NOTICE) file.

### Changed

- `.gitignore` now excludes the local `data/` directory and SQLite files (`*.db`, `*.sqlite`,
  `*.sqlite3`), so the runtime task database is never committed
  ([#17](https://github.com/RISHII7/taskpilot_mcp/issues/17)).

### Security

- Secret scanning with push protection, Dependabot alerts and security updates, and private
  vulnerability reporting are enabled for the repository.
- All third-party GitHub Actions are pinned to full commit SHAs, and every workflow declares
  least-privilege `permissions`.

[Unreleased]: https://github.com/RISHII7/taskpilot_mcp/commits/dev
