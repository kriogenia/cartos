# Feature: Targets and projections (M6)

Per-fund projections with scenarios, targets and a Monte Carlo range, driven by assumptions the user sets and stores in the app database (ADR-0002, ADR-0003). Loans are M7.

## API
- `GET /projections?horizon_years=10` (1 to 40): per fund `scenarios` (pessimistic, base, optimistic, monthly points with the value in four ways: nominal, today's money, after tax, both), `yearly` (base), `target`, `bands` (Monte Carlo), the plan in force and the observed return as a reference; plus the funds added together (`total`).
- `GET/PUT /projections/settings`: default return, scenario spread, inflation, tax rate.
- `PUT/DELETE /projections/plans/{fund_id}`: a fund's expected return, flat monthly contribution, target value and date (404 for non-funds, 422 for out-of-range values).

## Model (`domain/projections.py`)
- The return is a **net annual return (after fees)** that the user sets; the default is a modest 3%. The fund's own history is shown only as a reference, because 18 months cannot estimate an expected return. The spreadsheet's VAT/daily/annual fee model is therefore not used.
- Returns compound monthly at `(1 + annual)^(1/12) - 1`; each month `value = (value + contribution) x (1 + rate)`, so a deposit earns the month it is made. Never linear addition, never an average multiplied by 12.
- **Scenarios** = base return minus/plus the spread (default 2 points).
- **Contributions**: a flat monthly amount from the plan, otherwise the Bluecoins **scheduled transfers** month by month (what is still pending in the current month counts in the first projected month).
- **Today's money** divides by `(1 + inflation)^(years)`. **After tax** subtracts the tax rate times the unrealised gain (value minus own contributions): what is left if everything were sold. Both are off by default (tax rate 0).
- **Target**: months until each scenario reaches it (within the horizon) and the flat monthly contribution that reaches it by the date at the base return (closed form, tested by projecting it back).
- **Yearly roll-forward**: calendar-year contributions, start and end value and gain of the base case (the sheet's YTY view).
- **Monte Carlo**: 2,000 paths resampling the fund's own monthly returns with replacement (seed fixed, so results are reproducible); needs 12+ months of history. It can only repeat what history contained, so with 18 months it understates real uncertainty; the page says so.

## App database (`storage/`)
SQLite via SQLAlchemy, migrations with Alembic in `storage/migrations` (created and migrated on first use at `CARTOS_APP_DB_PATH`, default `data/cartos.db`). Tables `account_plans` and `app_settings`; decimals are stored as text so nothing is rounded. Re-importing a backup never touches it. The Docker API runs as the host user (`just docker-up`) so `data/` stays yours.

## Web (`#/projections`)
Filter row: fund (or all funds), horizon, "In today's money", "After tax" (enabled once a tax rate is set). Collapsible assumptions form and, for one fund, its plan form (percentages typed as `4.5`). Cards (base case at the horizon, range, own contributions, target), the scenario chart (one blue ramp, lighter = lower return, validated as ordinal in light and dark), the Monte Carlo chart, and the yearly table. A warning appears when the Bluecoins schedule has no contribution in some of the next 12 months.

## Finding on the author's data
Bluecoins schedules MiCartera contributions only from 2028-01 (150 a month): nothing between December 2026 and December 2027, while the spreadsheet plans 1,800 for 2027. Until a plan or a Bluecoins reminder fills the gap, the projection assumes no contributions for those months.

## Not yet
Loans in the totals and the paydown (M7); the property valuation and a net-worth projection; a fee model beyond the net-return assumption; correlation between funds (the total adds the funds' scenarios, it does not simulate them together).
