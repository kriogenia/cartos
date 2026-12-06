# Feature: Fund performance (M3)

Monthly, quarterly and yearly tables and summary metrics for market-valued funds (MiCartera Moderada, Vanguard). Treasury positions are excluded (`CARTOS_TREASURY_ACCOUNTS`, default `Banco de España`; M4).

## API
- `GET /funds`: summaries of every fund, largest first.
- `GET /funds/{id}/performance?period=month|quarter|year`: rows oldest first plus the summary. `id=0` is **All funds**: every fund pooled into one series (a transfer between two funds is neither a contribution nor a withdrawal); the page offers it when there are two or more funds. 404 for unknown ids and treasury accounts, 422 for a bad period.
Money is rounded to cents and ratios to 6 decimals at the API boundary; the domain keeps exact `Decimal`s.

## Definitions (`domain/funds.py`)
- **Value** = account balance at the end of the month (fees are already inside it).
- **Contributions** = transfers into the account net of withdrawals, plus opening balances. **Saveback** = income in the `Saveback` category (a broker bonus). **Fees** = expenses in the `Fees` category, shown as positive.
- **Market gain** = value - (contributions + saveback). **Investor gain** = value - contributions. Returns divide each by what was put in.
- **Monthly return** = Modified Dietz: change in market gain / (previous value + deposits and saveback weighted by the days they were invested; a partial month is measured over the elapsed days). This deliberately differs from the sheet (change / previous value), which overstates returns when deposits are large next to the balance (ADR-0006, `docs/plan/09-methodology-review.md`). In the first month it is market gain / money in. The sheet shows 0 for the first month's "variation"; the app shows the gain itself.
- **Quarter and year rows**: flows add up, state is the last month's, return chains the monthly returns (time-weighted). **YTD** gain/return reset in January.
- **Summary**: TWR (chained since the first month); annualised TWR and XIRR on own contributions (12+ months, since annualising less is misleading); volatility (annualised, 6+ months); max drawdown; annual fee rate = fees per year / average month-end value (12+ months); average monthly contribution.
- The current month is flagged `partial` ("so far") until its last day.
- Category and label names come from settings (`CARTOS_CATEGORY_*`). The `own-contribution` label is not needed by these metrics (all transfers in count as contributions); it is kept for broker bonuses that arrive as transfers.

## Web
`#/funds`: fund selector, Monthly/Quarterly/Yearly toggle, summary cards and a newest-first table (Saveback and Fees columns appear only when a fund has them). Negative numbers carry a minus sign as well as colour.

## Verification
- Unit tests use synthetic numbers computed by hand (`api/tests/domain/test_funds.py`); nothing from the real sheet is in the repo.
- Local check against the real files: `cd api && uv run python scripts/verify_spreadsheet.py ../sync/bluecoins.fydb ../sync/Dineros.xlsx`. The script checks the data against the sheet's own formulas, so the monthly-return column is compared with `change / previous value`, and the Dietz difference is printed next to it (e.g. Vanguard Sep 2026: 1.70% sheet-style vs 0.89%). Result on the author's data: the formulas agree (all early months match exactly); the remaining differences are the sheet's values being snapshots taken around the 1st of the next month, while the app uses the true month-end value (Vanguard Sep to Nov match exactly at the end of the 1st; in Aug/Sep the 150 contribution made on the 1st is counted a month later in the sheet).
- Data finding: Bluecoins has Vanguard saveback 12.50 in November where the sheet has 12.15.

## Not yet
Fee/VAT projection model and Monte Carlo (M6), charts (M5), per-fund treasury (M4).
