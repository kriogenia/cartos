# Backlog: pending features (documented, not started)

## Insurances and the mortgage bonus

**Status:** done as the Mortgage bonus page (`docs/features/mortgage-bonus.md`, ADR-0012): products with points, caps, conditions, keep checkboxes, per-product value and the cheapest combination. Premiums by policy year, renewal dates and a bundle discount followed (migration 0010). Still open: feeding renewal dates to the reminders, and a "keep anyway" flag.

**Goal.** One place that lists all insurances with their costs and details, with a checkbox per insurance to choose which ones to keep, and shows what that choice does to the mortgage (the bonified rate depends on holding some of them) and to the total cost.

**Why.** Today the Loans page takes a single number, "monthly cost of the products required for the bonus", and answers one question (when do they stop paying for themselves). Real decisions are per product: some are required by the bank, some earn a rate reduction, some are just cover you want.

### What it would hold (app database; Bluecoins stays read-only)
Per insurance:
- name, type (life, home, health, car, other), provider, what or who it covers;
- premium and how often it is paid, next renewal date, whether premiums change at renewal;
- sum insured / cover notes (free text, never priced by the app);
- **required by the lender** (cannot be dropped without losing the mortgage terms);
- **bonus points**: how much of the mortgage rate reduction this product earns (from the mortgage contract), for example 0.20 points;
- **keep** (the checkbox) and **keep anyway** (cover you want whatever the numbers say).

Prefill: Bluecoins already records home, life and health payments in an `Insurance` category; their annual amounts match the spreadsheet (home 407.41, life 423.56, health 621.96 a year in the sheet). The feature would propose one row per recurring item found there and let the user complete the rest.

### What it would answer
- The mortgage rate for a selection = rate without the bonus minus the points of the kept products.
- Per product: monthly interest saved today (`opening balance x points / 12`) against its monthly premium, the net benefit today, the month it stops paying for itself (the saving shrinks as the balance falls), and the total net benefit to the end of the loan. This generalises `insurance_break_even` (`domain/loans.py`) from one lump cost to a list.
- Scenarios side by side: keep everything, your selection, drop every optional product: payment, end date, total interest plus premiums to the end, and the difference. When dropping products raises the rate, show both ways of absorbing it (keep the payment and lengthen the loan, or keep the end date and raise the payment).
- A plain recommendation ("dropping the health insurance saves X a year from <date>"), clearly separated from the cover value, which the app does not price.

### Page sketch
Table with a "Keep" checkbox column, name, type, yearly cost, required, bonus points, saving today, break-even date; totals row for the selection; a chart of the cumulative net benefit of each scenario; a link to the Loans page for the resulting schedule. Renewal dates would also feed the reminders of M8.

### Inputs needed from the user
For each insurance: whether the bank requires it, the bonus points it earns (the mortgage contract), the premium and how often it is revised, the renewal date; plus the mortgage rate without any bonus. Until then the Loans page keeps working with the single "required products" cost.

### Acceptance
Unit tests with invented products; per-product break-even reproduced against the single-cost version when there is one product; the sheet's figures (the three yearly premiums, the payment of 719.11 with insurances and 695.28 with a 23.83 bonus) reproduced from the same inputs.

### Not decided
Whether premiums that rise with age (life insurance) are entered as a schedule by year; whether health insurance belongs here at all if the bank does not count it.

## Reminders: what is due soon

**Goal.** One list of what is coming up, so nothing has to be remembered: scheduled Bluecoins items (recurring transfers and bills), treasury maturities and coupons (already returned by `GET /treasury` as `upcoming`), loan payments, insurance renewals (once the insurance feature exists), and the date a cash interest rate changes (for example 12 December).

**Notes.** All the sources already exist in the API, so this is mostly a merge-sort-and-display feature with a date window and a way to dismiss or snooze an item (app database). Goals with dates ("6,000 in TradeRepublic by June") are covered by the allocation planner's minimum-balance steps, which report when each target is reached.
