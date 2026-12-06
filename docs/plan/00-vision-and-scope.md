# Vision and scope

## Problem
The author tracks spending, investments and loans in Bluecoins (Android) and keeps a hand-built spreadsheet (`Dineros.xlsx`) for investment analysis and projections. The spreadsheet is manual and duplicates data. The app derives the same analysis from Bluecoins automatically and adds targets, loan paydown, reminders and goals.

## Features (ordered by preference)
1. Overall state of all accounts (net worth, assets vs. liabilities).
2. Fund performance tables per month, quarter and year: contributions, fees, value, gains, returns, projections.
3. Graphs of fund evolution.
4. Targets and monthly investment plans per account, with loan paydown estimates.
5. Reminders and goals.

## Confirmed decisions
- Bluecoins is **read-only**; the app never writes to the backup (ADR-0001).
- App-owned data lives in a separate SQLite DB so re-imports never lose it (ADR-0002).
- Projections: deterministic scenarios first, Monte Carlo for funds with enough monthly history (ADR-0003).
- Forecast baseline comes from Bluecoins' scheduled transactions; app-side what-if overrides on top.
- Treasury (Letras/Bonos) is its own module, not a market-valued fund (ADR-0004).
- Splitwise counts toward net worth (ADR-0005).
- Local backup file first; Google Drive behind a `BackupSource` interface later. No app auth while local-only.

## Non-goals (for now)
- Entering transactions in the app.
- Multi-user, multi-currency conversion (data is all EUR; model keeps currency fields).
- Public deployment. A NAS and mobile (PWA) path is planned in M9 but not built earlier.
