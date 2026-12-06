# AGENTS.md

Guidance for AI agents (and humans) working on Cartos. Read `docs/plan/README.md` first.

## What this is
A local personal-finance app that derives account state, fund performance, projections and loan paydown from a **read-only Bluecoins backup** (`sync/bluecoins.fydb`) and the author's spreadsheet (`sync/Dineros.xlsx`). `api/` is Python (uv, FastAPI, Pydantic v2); `web/` is TypeScript + Svelte (Vite).

## Commands (use `just`)
`just setup` · `just api` · `just web` · `just lint` · `just fmt` · `just test` · `just check` (all CI checks) · `just hooks` (git hooks via prek) · `just docker-up` · `just gen-client` (after changing API schemas; a test fails if `web/openapi.json` is stale). Local-only check against the real sheet: `cd api && uv run python scripts/verify_spreadsheet.py ../sync/bluecoins.fydb ../sync/Dineros.xlsx`.
Run `just check` before proposing a change.

## Commit policy (important)
- **Never run `git commit`, `git push`, `git add -A` or rewrite history.** Prepare the change and a proposed commit message; the user reviews, commits and pushes.
- Changes must be **atomic**: one logical change per commit, with its tests and docs.
- Commit messages: imperative subject under 72 chars, body explaining why. End with the attribution line configured for the session.

## Data rules
- `sync/`, `data/` and `.env` hold personal financial data. **Never commit, print in full, or copy them into docs/tests.** Tests use small anonymized fixtures.
- The Bluecoins backup is **read-only** (ADR-0001). Open it with `?mode=ro&immutable=1` or on a copy. App-owned data goes in the separate app DB (ADR-0002): change its schema only with an Alembic migration in `api/src/cartos/storage/migrations`, and keep decimals as text.
- Do not send personal data to external services. The one exception is the author's own Google Drive through the configured service account (ADR-0010, ADR-0011).

## Architecture rules (see `docs/plan/04-architecture.md`)
- Dependencies point inward: `api/routers` -> `services` -> (`ingest`, `storage`) -> `domain`. `domain/` is pure: no I/O, no framework imports.
- Money is `Decimal`, never `float`. Bluecoins amounts are integers x 1,000,000, kept exact in the ledger. Round **balances** to cents once (`domain/money.to_cents`), never individual rows.
- Bluecoins quirks (`deletedTransaction` 6=live, `reminderTransaction` 9=scheduled, transfer legs, linked fee expenses) are normalized in **one** place: `ingest/bluecoins/normalize.py`. See `docs/plan/01-bluecoins-data-model.md`.
- The web client calls same-origin `/api` (Vite proxy in dev, nginx in Docker). Do not hard-code API hosts in the web app.
- Routers stay thin (parse, call a service, return a Pydantic schema). OpenAPI is the contract for the web client.
- Category/label meaning (e.g. `Unrealized Gain`, `Fees`, `Saveback`, `own-contribution`) comes from settings, not hard-coded strings scattered in code.

## Code style
- Python 3.12+, `ruff` (lint + format, line length 100), `mypy --strict`. Type everything.
- Web: strict TypeScript, ESLint, Prettier (single quotes), `svelte-check`.
- Charts are hand-written SVG (`web/src/lib/charts`, ADR-0007) and follow `docs/features/charts.md`: one y-axis, no dual axes, a table twin, tooltip and keyboard support, colours from the validated tokens in `app.css`. Do not add a chart library without asking.
- The allocation planner (`domain/allocation.py`) is the one place that simulates where money goes month by month; keep its order of operations (interest, regular loan payments, then the steps) documented in `docs/features/planning.md` and covered by tests.
- Add a test with every behaviour change. Metric formulas get unit tests (synthetic numbers, never real ones); golden tests reproduce spreadsheet values (`docs/plan/05-metrics-and-projections.md`).

## Docs are part of the change
Update `docs/plan` (status board in its README), add an ADR in `docs/decisions` for any non-trivial decision, and a note in `docs/features` when a feature lands.

## Dependencies
Only add well-known, maintained packages and say why in the commit message (e.g. SQLAlchemy and Alembic for the app database). Do not add unfamiliar packages without asking the user.
