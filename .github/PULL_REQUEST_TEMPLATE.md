## Summary

<!-- What does this PR do and why? Link the issue: "Fixes #123" / "Refs #123". -->

## Type of change

<!-- Keep the lines that apply. The PR TITLE must be a Conventional Commit, e.g. "feat(tools): add task priority". -->

- [ ] `feat`: new functionality
- [ ] `fix`: bug fix
- [ ] `docs`: documentation only
- [ ] `refactor` / `perf`: no behaviour change / faster
- [ ] `test` / `build` / `ci` / `chore`: tooling and maintenance
- [ ] **Breaking change** (describe the migration below)

## What changed

<!-- Bullet the notable changes. Mention design decisions and alternatives you rejected. -->

-

## How was this tested?

<!-- Commands you ran, new tests added, manual steps. Paste relevant output. -->

```
uv run pytest --cov
```

## Screenshots / logs (if applicable)

## Checklist

- [ ] I branched from `dev` and this PR targets `dev`
- [ ] The PR title follows [Conventional Commits](https://www.conventionalcommits.org/)
- [ ] My commits are atomic and have meaningful messages (this repo does **not** squash)
- [ ] Tests added or updated, and `uv run pytest` passes
- [ ] `uv run ruff check .`, `ruff format --check .` and `uv run mypy` pass
- [ ] Docs updated where behaviour or configuration changed
- [ ] `CHANGELOG.md` updated under `[Unreleased]`, **or** the `skip-changelog` label applies
- [ ] No secrets, tokens or personal data are committed
- [ ] I have read [CONTRIBUTING.md](../CONTRIBUTING.md)

## Breaking changes / migration notes

<!-- Delete this section if not applicable. -->
