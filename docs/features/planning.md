# Feature: Allocation planner (M8)

An ordered table of rules for the money left each month, simulated month by month, with several plans compared side by side. This is the part of M8 the author asked for first; the "due soon" reminders view is still pending (see `docs/plan/10-backlog.md`).

## The idea
Each month a **surplus** arrives (the salary, at month end). It is spent in a fixed order:
1. the **regular payment of every loan** (mortgage and car loan) comes out first;
2. what is left goes down the plan's **steps**, in the order of the table:
   - **Put a fixed amount each month** (any account), for example Vanguard 50;
   - **Keep at least this balance** (cash or fund): tops the account up to a target, then stops until it falls below it again, for example TradeRepublic 6,000 and Santander 6,000;
   - **Extra payments to a loan**: everything that is left until the loan is repaid;
   - **Everything that is left** (cash or fund), for example MiCartera;
3. money no step takes stays as cash (earning nothing), so nothing disappears.

Several plans share the same starting balances and accounts, so their final net worth is directly comparable. A reference "keep it all as cash" is always computed.

## Inputs
- **Monthly surplus** (`PUT /planning/settings`): what is left after living costs, *before any loan payment*. The page suggests the median of the last six full months of income minus spending in bank and cash accounts (loan interest excluded, transfers are not spending) and shows the breakdown: surplus, minus the regular loan payments, equals what the steps allocate. A one-off month (a car purchase) bends a median much less than a mean, but check the figure.
- **Cash interest** (`PUT/DELETE /planning/cash-terms/{id}`): rate now, optionally a later rate from a date, optionally a cap ("only the first 25,000 earn interest"). Interest is credited monthly on the balance up to the cap; if the rate changes inside a month the month uses the days-weighted rate (3% to 2.5% on 12 December: 11 days at 3%, 20 days at 2.5%).
- **Fund returns**: the net annual returns of the Projections page (a fund's own plan or the default).
- **Loans**: rate, payment and first payment date from the Loans page (inferred from Bluecoins, entered terms, or the estimate for a new loan). A loan that still needs its terms is left out and the page says so.
- **Plans** (`POST/PUT/DELETE /planning/plans`): a name and the steps; saving rejects steps that cannot work (an extra loan payment into a bank account, a minimum balance without a target, ...). At most 10 plans. Each step can carry an optional **note** (up to 200 characters, migration 0008) for why it is there; the simulation ignores it.

## What it shows (`#/plan`)
- The surplus form with the committed loan payments and what is left.
- **Where a euro works hardest today**: the rate of every destination (a loan's rate is a certain saving; cash interest can change; a fund's return is an assumption), including a rate change coming up.
- The plan editors (steps with move up/down, duplicate, delete, "start from an example", and a note field under each step's action).
- A comparison table: final net worth, how far behind the best, gain over keeping the cash, when each loan is repaid, when each minimum balance is reached, interest earned and loan interest paid.
- A chart of each plan's net worth **minus** keeping the cash, or minus the best plan (net worth itself is dominated by the mortgage, which is the same in every plan, so only the difference tells plans apart).
- For one plan: cash and loans over time, funds over time, and a table of where the surplus goes each month for the first year (each step's note appears under its column header).

## Conventions and limits
- Everything happens at month end: interest and returns on the opening balance, then loan payments, then the steps. A deposit therefore starts earning the following month (the Projections page assumes it earns the month it is made).
- The first simulated month is the current one (its surplus is assumed to arrive at its end); a loan whose payment for this month was already made does not pay again.
- Salary is constant; cash interest is credited net of the tax rate entered per account (TradeRepublic: 19%); fund gains are taxed only to rank plans (set the rate on the Projections page); fund returns are assumptions, so use the comparison to rank strategies, not as a forecast.
- A month whose surplus does not cover the regular loan payments is flagged as a shortfall and the gap is taken from the money set aside.

## Example (the author's data, December 2026, 10 years)
With the suggested surplus, 1,186 a month is left after the two regular loan payments. "Loan first, then the 6,000 buffers, then MiCartera" ended 136 ahead of "6,000 buffers first, then the loan" (the car loan costs 4.49% while the buffers earn 2.5% after 12 December, so delaying it three months costs a little interest). Both ended about 500 ahead of putting everything in MiCartera at an assumed 3%, and far ahead of leaving the money in TradeRepublic. The ranking depends on the assumed fund return: at a return above the loan's 4.49% investing would win.

## Verification
Unit tests with invented accounts computed by hand (`api/tests/domain/test_allocation.py`: the weighted rate change, the cap, the waterfall order, committed loan payments, loan payoff and the leftover moving on, shortfall, invalid steps, two plans compared), repository and API tests (the first two months checked by hand: 1.25 and 3.37 of interest, the 500 payment committed first), and the page driven through a real browser on the author's backup with a throwaway database.

## Not yet
Salary changes, one-off inflows or expenses, other taxes, goals with dates ("6,000 by June") beyond the minimum-balance steps, and the reminders view.

## Tax and saveback

- **Tax on interest:** each cash account has a tax rate; interest is credited net, and the yields table shows the rate after tax.
- **Saveback bonus:** a *fixed* step into a cash account or fund can have a monthly bonus. The editor suggests your typical saveback (the average of the last six full months, needs two or more) as a one-click value. The bonus is earned only in months the step is fully funded, so the comparison shows what the deliberate 50 €/month into Vanguard is worth (about 12 € a month in the author's data) rather than treating it as a plain 3% investment.
- **Ranking:** plans are ranked by wealth after tax on fund gains; the bonus counts as a gain.

## On the overview

The overview shows a box with what the best-ranked plan does with the coming month's surplus (first simulated month): each step that takes money, what stays as cash, and any shortfall. It appears once a surplus is entered and a plan can run; with no plans it links to the Plan page.

## Moving money between accounts (transfer steps)

A `transfer` step takes money out of a cash account or a fund, **once**, in the month you choose (this month when empty), and sends it to another cash account, fund or a loan. Leave the amount empty to move everything the source holds. Typical use: sell a fund to repay a loan faster, and compare that plan with keeping the fund.

- **Order:** a transfer runs after interest, fund growth and the regular loan payments, before the surplus steps, and it does not use up the surplus.
- **Tax:** selling a fund pays tax on the share of the sale that is gain: `sale x (value - cost) / value x rate`, where cost is what was paid in (contributions plus saveback) and the rate is the *tax rate* on the Projections page. The cost of what stays invested is reduced proportionally. With no rate set the sale is untaxed and the plan says so. Cash has no tax.
- **Loan:** the proceeds repay principal; whatever the loan cannot take stays as cash.
- **Comparison:** the table has a *Tax on sales* column when a plan sells a fund. The money a repaid loan frees goes wherever the later steps send it (cash earns nothing unless a step says otherwise), so end the plan with a step that invests it if that is what you would do.
- **Break-even:** the sale only wins while the loan rate beats the fund's after-tax return, and a loan's saving is certain while a fund's return is an assumption; rerun the plans at a few returns before deciding.

## The fund return assumption

A fund's return in the planner is the assumption set on the Projections page (the default, or the per-fund value), not its history. The yields table shows what each fund actually returned per year (time-weighted, needs a year of history) next to it, because a short, volatile history is a weak predictor: with 18 months and a few points of volatility the uncertainty is larger than the return itself. Change the assumption there and the planner follows.

## Choosing the plan you follow

Each saved plan has a **Use this plan** button. The plan you choose is the one the overview box ("Where to put this month's surplus") and the loans page (best-plan line and year-by-year table) use. With no choice, or if the chosen plan is deleted, they fall back to the best-ranked plan, and the overview says so. The choice is stored in the app database settings (`planning.active_plan_id`); `PUT /planning/settings` changes only the fields you send (`active_plan_id: null` clears it).

## Money I expect to receive (inflow steps)

An `inflow` step is money arriving from outside on a date (a bonus, a tax refund, a sale): an amount, the month it arrives and where it goes (cash, a fund or a loan). It is not part of the monthly surplus and it runs in its month together with transfers.

- **Backup account:** when the destination is a loan, the loan takes only what it owes; the rest goes to the step's *backup account* (a cash account or a fund) instead of staying unassigned. Transfers have the same backup.
- **Ranking:** plans are ranked on *after-tax net worth minus the money that arrived from outside*, and the advantage chart and *gain over keeping cash* do the same, so a plan is judged on what it does with the money and not on having it. Add the same inflow to every plan you want to compare; the comparison table shows an *Expected inflows* column when any plan has one.
