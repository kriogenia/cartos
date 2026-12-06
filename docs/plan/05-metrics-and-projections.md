# Metrics and projections

All money is `Decimal`. Every formula below gets a unit test, and golden tests reproduce the spreadsheet (see [02](02-spreadsheet-analysis.md)).

## Fund metrics (per fund, per period: month, quarter, year, YTD, inception)
- Contributions (own), saveback, fees, ending value.
- **Market gain** = value - Σ(all income: contributions + saveback).
- **Investor gain** = value - Σ(own contributions).
- Returns: market gain / Σ income; investor gain / Σ own contributions.
- Monthly return = Modified Dietz: Δ market gain / (previous value + deposits weighted by the time they were invested), not the sheet's Δ gain / previous value (ADR-0006); growth factor = 1 + monthly return.
- YTD profit/return (gain reset on the first month of the year).
- Cumulative contributions and saveback; average monthly contribution; annual fee rate (fees per year / average value, 12+ months).
- Annualised TWR (compounded, 12+ months), volatility (annualised, 6+ months), max drawdown.
- TWR (chain-linked monthly) and XIRR on own contributions (12+ months).

See [09-methodology-review](09-methodology-review.md) for what changed from the spreadsheet and what projections, taxes and treasury accrual still need.

## Treasury (Letras / Bonos)
- Position: id, type, duration, nominal, cost, purchase date, maturity date, status (active / matured / reinvested).
- Profit per position = nominal - cost (+ coupons); return = (nominal - cost) / nominal; annualized by duration.
- Portfolio: outstanding nominal, max invested, running cash balance, profit per year, average annual profit, upcoming maturities (feeds reminders).
- No market value: value = cost + accrued discount (linear); net worth subtracts the unaccrued discount. Details: `docs/features/treasury.md`.

## Projections
- **Deterministic:** `value_next = (value + planned contribution + expected saveback) x (1 + monthly return)`, minus projected fees. Monthly rate is derived from a **user-set annual return assumption** (compounded: `(1 + annual) ^ (1/12) - 1`), with the fund's annualised TWR shown as a reference only; 18 months of history is too short to be the default (see 09). Never add returns linearly or use the arithmetic mean. Scenarios: pessimistic / base / optimistic (rate offsets). Yearly roll-forward (YTY view) with a planned yearly contribution.
- **Fee model (Santander fund):** VAT 21%, daily fixed fee, annual fee; parameters in app DB (open question, see [08](08-open-questions.md)).
- **Monte Carlo:** bootstrap of observed monthly returns, percentile bands (p10/p50/p90), only when a fund has at least N months of history (N configurable, default 12). Applies to MiCartera (since 2025-07) and Vanguard (since 2026-08, enable when it reaches N).
- Planned contributions come from Bluecoins scheduled transfers; app overrides (target monthly investment per account) replace them in what-if runs.

## Loans and mortgage
- French amortization from principal, TIN and term: payment = `P r / (1 - (1+r)^-n)`; mortgage example: 157,500 at 2.2%, 360 months -> 598.03.
- Paydown projection: baseline from scheduled transfers; overrides: extra monthly payment, lump sum. Output: balance curve, payoff date, interest saved.
- With insurances: payment 719.11 (sheet); insurance break-even analysis (when remaining life-insurance premiums exceed the benefit) answers the sheet's TODO.
- Reconcile with the Bluecoins account balance (`Hipoteca` -156,259.47 after 4 principal payments).
- Car loan: same engine; terms (rate, installments) are inputs stored in the app DB.

## Net worth
Σ assets (banks, cash, funds, treasury cost basis, property, Splitwise positive) - Σ liabilities (mortgage, car loan, Splitwise negative). Scheduled (future) rows are excluded from balances.
