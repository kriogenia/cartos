# ADR-0009: Allocation planner design

Status: accepted

Context: the author wants to enter rules such as "keep 6,000 in two bank accounts, keep 50 a month going to a fund, put the rest into a loan until it is gone, then resume investing", see the effect month by month, and compare strategies, including cash interest that changes on a known date.

Decision:
- A plan is an **ordered table of steps** (fixed amount, minimum balance, extra loan payment, the rest) served top to bottom every month from a **monthly surplus**. Order is priority; it is stored in the app database with its steps (migration 0004).
- The **surplus is defined before any loan payment**, and the regular payments of all loans are committed first in every plan. This makes plans comparable, avoids double counting a payment the surplus already excluded, and frees money automatically when a loan ends.
- Plans share one **universe** of accounts and starting balances, so final net worth is comparable; a "keep it as cash" reference is always computed. Plans are compared by the **difference** to a baseline, because the mortgage dominates absolute net worth.
- Month-end timing, deterministic, fund returns as assumptions; money that no step takes stays as cash.
- Cash accounts carry optional interest terms (rate, a later rate from a date, a cap) with a days-weighted rate in the month of a change, and a **tax rate on the interest** (credited net, rounded once per month).
- A fixed step can carry a **monthly bonus** (e.g. a saveback) earned only in months the step is fully funded, so dropping or crowding out the step also drops the bonus. The bonus is not added to the fund's cost basis, so it is taxed as a gain. Plans are ranked by **after-tax wealth** (the projection tax rate applied to fund gains; 0 = pre-tax); the simulation itself is not affected.
- Migration 0005 adds `cash_terms.tax_rate` and `allocation_steps.bonus`.
- The plan you **follow** is chosen explicitly and stored as a setting (no migration); without one the best-ranked plan is used. An **inflow** step (money arriving on a date) and a **backup account** on transfers and inflows (migration 0007) route what a loan cannot take; ranking excludes outside money (`net_value`).
- A **transfer** step (migration 0006: `source_account_id`, `start_date`) moves money once between accounts in its month, after the regular loan payments and before the surplus steps; selling a fund pays tax on the gain share of the sale (cost basis reduced proportionally), and a loan takes only what it owes.

Consequences: results answer "which order is best under these assumptions", not "what will happen"; a different salary or a one-off requires changing the surplus; only taxes on cash interest and on fund gains (for the ranking) are modelled; other taxes are not.
