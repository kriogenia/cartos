# Roadmap

Each milestone is a sequence of **atomic commits** that the user reviews, commits and pushes (the agent never commits or pushes). Update the status board in [README](README.md) when a milestone lands.

## M0 Repo and tooling
- Layout (`api/`, `web/`, `docs/`), `uv` project, Svelte+TS scaffold, `.gitignore` (includes `sync/`).
- `justfile` (`setup`, `lint`, `fmt`, `test`, `api`, `web`, `check`, `gen-client`), `.pre-commit-config.yaml`, `AGENTS.md`, Dockerfiles + compose.
- Accept: `just check` passes on an empty app; `docker compose up` serves health endpoints.

## M1 Bluecoins ingest
- `BackupSource` + `LocalFileSource`; `BluecoinsReader` with normalization (amount units, dates, `deletedTransaction`, `reminderTransaction`); transfer pairing; category/label classification by settings.
- Anonymized fixture DB built from the real schema; unit tests; `/imports` endpoint and CLI.
- Accept: reproduces balances listed in [01](01-bluecoins-data-model.md) for the real backup (manual check).

## M2 Overview
- Net worth (incl. property and Splitwise), assets vs. liabilities, per-account balances as of a date; Overview page.
- Accept: values match Bluecoins; scheduled rows excluded.

## M3 Fund performance
- Santander-style and Vanguard-style metrics; month/quarter/year tables; endpoints and UI.
- Accept: unit tests with hand-computed numbers; the data columns (values, contributions, gains, YTD) match the spreadsheet via `scripts/verify_spreadsheet.py`. The monthly return differs from the sheet by design (Modified Dietz, ADR-0006).

## M4 Treasury
- Value positions at cost + linear accrual and show the unaccrued discount (see 09).
- Positions derived from the structured notes in Bluecoins (ADR-0004), profit, upcoming maturities.
- Accept: total profit 268.96 and max invested 9,000 reproduced (done, via `scripts/verify_spreadsheet.py`).

## M5 Graphs
- Value vs. contributions, returns, fees, fund comparison (growth of 100) and net worth history. Done: see `docs/features/charts.md`.

## M6 Targets and projections
- Compounding only, CAGR not arithmetic mean, user-set return assumption with a range, real vs nominal, optional after-tax view (see 09).
- App DB + Alembic; targets and monthly plans per fund; deterministic scenarios and yearly roll-forward; Monte Carlo for funds with 12+ months. Done: see `docs/features/projections.md`. Loan paydown is M7; the property valuation is still open.

## M7 Loans
- Amortization engine, mortgage and other loans, extra payments (shorten the term or lower the payment), prepay-versus-invest, insurance break-even. Done: see `docs/features/loans.md`.
- Accept: payment 598.03 and the real payments reproduced to the cent (done, via `scripts/verify_spreadsheet.py`).

## M8 Allocation planner (replaces "goals and reminders")
- Done: monthly surplus, ordered steps (fixed amount, minimum balance, extra loan payments, the rest), cash interest terms (a rate change on a date, a cap), several plans compared month by month, yield ranking. See `docs/features/planning.md`.
- Pending (in `docs/plan/10-backlog.md`): a "due soon" reminders view that surfaces scheduled Bluecoins items, treasury maturities and insurance renewals.

## M9 Drive sync and NAS
- Done: `GoogleDriveSource` (service account, cached download of the Bluecoins sync file, offline fallback). See `docs/features/drive-sync.md` and ADR-0010.
- Done: app database backed up to one Drive file after each change, `cartos backup` / `cartos restore` (ADR-0011).
- Pending: NAS deployment doc, auth plan, PWA path.

## Backlog (documented, not scheduled)
See [10-backlog](10-backlog.md). The mortgage bonus page (insurances with keep/drop checkboxes) is done: `docs/features/mortgage-bonus.md`.
