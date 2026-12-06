# Methodology review: what the spreadsheet gets right, wrong or leaves out

The spreadsheet (`sync/Dineros.xlsx`) is the starting point, not the specification. This is a critical review of its methods. "Done" means implemented and tested; the rest feeds the roadmap.

## Fixed in M3
| Spreadsheet | Problem | App |
|---|---|---|
| Monthly return = change in gain / **previous value** | Ignores money added during the month. With a 50 deposit + 12 saveback on a 60 fund, one month shows 1.70% where the capital actually at work gives 0.89%. Small for MiCartera (-1.157% vs -1.129%), large for small or fast-growing funds. | **Modified Dietz**: change in gain / (previous value + deposits weighted by the days they were invested). First month keeps gain / money in. See ADR-0006. |
| "Fees as a share of everything put in" (cumulative) | Not comparable with anything. | Fees per year as a share of the **average value** (needs 12 months), the same basis funds quote costs on. |
| Annual figure = average monthly return x 12 (YTY sheet) | Returns compound; averaging and multiplying overstates growth, and 2025 was extrapolated from 5 months. | **Annualised TWR** via compounding, only with 12+ months. |
| No risk measures | A 3% return with -4% drawdowns is a different thing from a smooth 3%. | **Volatility** (annualised, 6+ months) and **max drawdown**. |
| (not in the sheet) | Investor view | **XIRR** on own contributions (12+ months); TWR for the manager's view. They differ when deposits are late. |

Kept, because they are sound: market gain vs investor gain (separates the broker's saveback from your own money), net-of-fee gains (the balance is the real value), chain-linked period returns, YTD resetting in January.

## To address in later milestones
1. **Projections (done in M6, see `docs/features/projections.md`).** The sheet adds the average monthly return linearly (`PREV + avg`) and compounds a "geometric mean" of annual factors where one year is extrapolated. Instead:
   - compound, never add; use CAGR, not the arithmetic mean (volatility drag makes the mean overstate growth);
   - **18 months of history cannot estimate an expected return.** The standard error of a monthly mean is roughly volatility/sqrt(n); with ~5% annual volatility over 1.5 years it is wider than the return itself. Default to a user-set assumption, show the historical figure only as a reference, and always show a range (scenarios, then Monte Carlo);
   - report **real** (inflation-adjusted) values next to nominal ones: a 10-year horizon at 2% inflation loses about a fifth of purchasing power. Needs an inflation setting.
2. **Treasury accrual (done in M4, see `docs/features/treasury.md`).** In Bluecoins the transfers move the **nominal** and the discount is booked as income on the purchase date (`Beneficio Letras`). So the treasury account is worth nominal in net worth and the profit appears on day one, while economically the position is worth cost plus interest accrued to date. The overstatement is small today (tens of euros) and grows with size. M4 values positions at cost + linear accrual (and shows the unaccrued discount); coupons and taxes at maturity stay as recorded.
3. **Taxes (optional after-tax view done in M6).** Fund gains are taxed on sale, and Letras at maturity; Bluecoins values are pre-tax, so net worth and projections overstate what you could spend. Add an optional estimated tax rate on unrealised gains (Spain taxes savings income at progressive rates, roughly 19-30%; verify the current scale before using it) to show an after-tax net worth and after-tax projections.
4. **Net worth caveats (M2).** The property is carried at its purchase price (198,000) and never revalued; the treasury at nominal (above); the car is booked as an expense, so it counts as zero while its loan counts in full (recording guide item 10). Add a manual property valuation setting and label both in the UI.
5. **Mortgage insurance break-even (done in M7, see `docs/features/loans.md`; needs the unbonified rate and the products' monthly cost as inputs).** The sheet's TODO asks when life insurance stops being worth paying. The right comparison is the premium against what it buys: the interest saved by the **bonified** rate (the 2.2% TIN is conditional on products) plus the value of the cover. That needs the **unbonified TIN and the bonus conditions**, which are not in the sheet or Bluecoins. Also model "reduce term vs reduce payment" for extra repayments and any early-repayment fee.
6. **Benchmarks (M5/M6).** Compare fund returns with the treasury yield (a near risk-free baseline you already hold) and with inflation: excess return over Letras is the honest measure of whether the funds pay for their risk.
7. **Financial-health indicators (proposal, not started).** Standard figures the data supports: loan-to-value (mortgage / property), liquid assets (bank + cash), months of runway (liquid assets / average monthly spending), savings rate, debt payments / income. They need decisions first: which categories count as spending (the Santander account carries large reconciliation entries, `Ajuste Santander`, that would distort them) and which as income.

## Data-quality notes
- Fund values in the sheet are snapshots around the 1st of the next month; the app uses month-end (see `docs/features/fund-performance.md`).
- Vanguard November saveback: Bluecoins 12.50, sheet 12.15.
