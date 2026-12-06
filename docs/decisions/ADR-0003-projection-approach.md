# ADR-0003: Projection approach

Status: accepted (implemented in M6)

- The return is a **net annual return set by the user** (default 3%, per fund or global); the fund's annualised history is only a reference because 18 months cannot estimate an expected return (`docs/plan/09-methodology-review.md`).
- Compounding is monthly; never linear addition or an average times 12. Scenarios are the base return minus/plus a spread (default 2 points).
- Contributions come from a flat plan the user sets, otherwise from the Bluecoins scheduled transfers.
- Optional views: today's money (inflation) and after tax (rate on the unrealised gain).
- Monte Carlo resamples the fund's own monthly returns (needs 12+ months) and is presented as a rough range, not a forecast.
- No separate fee model: the assumed return is net of fees.
