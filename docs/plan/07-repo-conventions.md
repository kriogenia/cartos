# Repo conventions

## Workflow
- **Atomic commits.** One logical change per commit, with tests and docs. The agent prepares changes and a proposed commit message; **the user reviews, commits and pushes.** The agent never runs `git commit` or `git push`.
- Docs are part of the change: update `docs/plan`, `docs/decisions` (ADR for any non-trivial choice) and `docs/features` in the same commit.
- Real data (`sync/`) is never committed. Tests use anonymized fixtures.

## AGENTS.md (to write in M0) must cover
Project purpose; layout; commands (`just ...`); layering rules (domain has no I/O; routers are thin); Decimal-only money; normalization of Bluecoins quirks in one place; read-only backup rule; testing (golden tests vs. spreadsheet); no secrets; commit policy above; where docs live.

## Tooling
- Python: `uv`, `ruff` (lint + format), `mypy` (strict on `domain/`), `pytest`.
- Web: `eslint`, `prettier`, `svelte-check`, `vitest`.
- Git hooks run with [`prek`](https://github.com/j178/prek) (a fast drop-in for `pre-commit`, same `.pre-commit-config.yaml`): ruff, mypy, eslint/prettier, svelte-check, end-of-file/trailing whitespace, large-file and secrets checks, block `sync/`.
- `justfile` targets: `setup`, `lint`, `fmt`, `test`, `api`, `web`, `check`, `hooks`, `gen-client`, `docker-up`.
- Dockerfiles for `api` and `web`; `docker-compose.yml` mounts `sync/` read-only.
