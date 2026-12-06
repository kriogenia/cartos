# Feature: Overview (M2)

Net worth, assets vs. liabilities and per-account balances, from the imported Bluecoins ledger.

## API
`GET /overview?as_of=YYYY-MM-DD` (optional date: balances up to the end of that day). The first call imports the backup if nothing was loaded yet (`api/deps.py:get_ledger`); `POST /imports` reloads it. Response: `net_worth`, `assets_total`, `liabilities_total`, `shared_balance`, `accounts[]` (assets first, then by size), `by_kind[]` (signed totals by account type). Amounts are strings with two decimals.

## Rules (`domain/overview.py`)
- Scheduled (future) rows are excluded; hidden accounts and the "(No Account)" placeholders are left out.
- Net worth = assets - liabilities = the sum of all balances. Liabilities (mortgage, loans) hold negative balances.
- Splitwise (virtual account) counts with its sign (ADR-0005); `shared_balance` is shown as "Shared pending" (positive = owed to you).
- Each account balance is rounded to cents **once** (`domain/money.to_cents`); totals sum those rounded balances so the tables add up. Individual rows stay exact: Bluecoins stores sub-cent amounts and micro-unit noise, and rounding rows made Splitwise 33.01 instead of 33.00.

## Web
The client calls same-origin `/api` (proxied to the API by Vite in dev and by nginx in Docker); see `docs/plan/04-architecture.md`.

`web/src/lib/OverviewPage.svelte`: cards (net worth, assets, liabilities, shared pending), assets and liabilities tables, composition bars by type (values shown next to each bar, not colour-only), "As of" date and "Reload backup".
API types are generated: `just gen-client` writes `web/openapi.json` and `web/src/lib/api-schema.d.ts` (via a pinned `npx openapi-typescript@7.13.0`, because it does not support TypeScript 6 as a dependency). `api/tests/test_openapi_snapshot.py` fails when the committed spec is stale.

## Verified on the real backup
Net worth 43,279.13 = assets 216,538.60 - liabilities 173,259.47; Splitwise 33.00. Per-account balances equal Bluecoins'.

## Not yet
No net-worth history chart (M5), no treasury-specific or fund breakdown (M3-M4). The UI was type-checked and unit-tested for its logic but not visually reviewed in a browser by the agent.

The "Where to put this month's surplus" box comes from the planner; see [planning](planning.md).
