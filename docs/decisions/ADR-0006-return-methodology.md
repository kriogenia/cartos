# ADR-0006: Return methodology (Modified Dietz, time-weighted chaining)

Status: accepted

Context: the spreadsheet computes a monthly return as change in gain / previous value, which ignores deposits made during the month and overstates returns for small or growing funds.

Decision:
- Monthly return = Modified Dietz: change in market gain / (previous value + deposits and saveback weighted by the share of the period they were invested). For a partial current month the period ends at the reference date. With no previous value the return is gain / money in (as in the sheet).
- Weekly rows apply the same Modified Dietz formula over the ISO week's days; they are not chained into months.
- Longer periods chain the monthly returns (time-weighted). Annualise by compounding, only with 12+ months. Volatility needs 6+ months; XIRR and fee rate need 12+.
- Fees stay inside performance (returns are net of fees); saveback is an external inflow for the market view and a gain for the investor view.

Consequences: numbers differ from the spreadsheet by design (documented in `docs/plan/09-methodology-review.md`); `scripts/verify_spreadsheet.py` still checks the data against the sheet's own formula.
