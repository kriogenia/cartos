# Feature: Mortgage bonus

What a mortgage costs depending on the products you hold to earn the rate bonus ("bonificación"): salary paid in, insurances, investments. Tick products on and off and see the rate, the payment, the monthly cost with the products, and the cost to the end of the loan; compare with keeping everything, keeping only what is always kept, and the cheapest combination. Decision record: [ADR-0012](../decisions/ADR-0012-mortgage-bonus-model.md). Replaces the "insurances and the mortgage bonus" backlog item (`docs/plan/10-backlog.md`), except renewals and rising premiums.

## Inputs (app database, migrations 0009 and 0010; never in the repo)
From the loan contract (the FEIN's "other obligations" section), entered on the page:
- **Terms**: the rate without any bonus, the date of the first payment charged at the bonified rate (the end of an initial fixed-rate period), the maximum total bonus and an optional cap per group (income and payments, insurance, investment).
- **Bundle discount** (optional): tiers of a discount on the combined yearly premiums of the kept products marked "in the bundle" (e.g. a bank's insurance payment plan: 3% from 500.01 a year, 4% from 1,000.01, ...), and the minimum number of such policies (usually 2).
- **Products**: name, group, points (percentage points), cost a year while kept, what you would still pay a year if you dropped it (e.g. the fire insurance the law requires on the home, bought elsewhere), "always kept" (e.g. the salary account: not an option), and a condition: a premium **above** a minimum (insurance) or a linked account worth **at least** a minimum (investment, checked against the Bluecoins balance). Optionally a **premium schedule by policy year** with the **renewal date** (a term life policy's price table, which rises with age): the editor reads rows pasted from the policy, taking the year first and the last amount on the line (`1.083,74 €` works). Before the table the current cost applies; after it, its last premium. "In the bundle" marks the policies that earn the bundle discount.
- **Suggestions**: every item in the Bluecoins `Insurance` category (`CARTOS_CATEGORY_INSURANCE`) that is not yet a product, with its last payment as the yearly cost to check.

The loan itself (balance, rate, payment, next payment, end date) comes from the Loans page logic (`services/loans.py`).

## Model (`domain/mortgage_bonus.py`)
- **Points**: products kept and meeting their condition add up per group; each group is capped, then the total. Points over a cap earn nothing, so a product can be dropped at no cost to the rate.
- **Rate** = rate without bonus - points, from the first bonified payment. Until then the current rate and payment apply.
- **Payment**: recalculated when the bonified rate starts, over the payments left, so the **end date does not move** (the bank keeps the term and changes the payment). The few cents a rounded payment leaves go into the last payment.
- **Cost** of a choice = interest still to pay + products, **month by month** over the payments left: each kept product's premium for the policy year that month falls in (its schedule, or the current cost), the "if dropped" amount of the others, minus the bundle discount (the tier for the kept bundled premiums of that month, if there are enough of them). Shown to the end of the loan and for the first 12 bonified payments; the discount is reported separately. Dropping a bundled policy can therefore also cost the discount on the others.
- **Value of a product** = cost without it - cost with it, given the rest of the selection (positive: keeping it saves money). "Adds now" shows the points it adds after the caps.
- **Cheapest**: every combination of the optional products is priced (at most 12 optional products; one schedule per distinct rate, so it is fast). On a tie the combination that keeps more products wins.
- Reproduces the contract's payments to the cent from the recorded balance (the full-bonus and the no-bonus payment of tramo B).

## API
- `GET /mortgage-bonus`: mortgages (first) and loans, with whether bonus terms are entered.
- `GET /mortgage-bonus/{account_id}?selected=1,2`: the loan, terms, products (eligibility and value), the selection (saved one, or the ids in `selected`; empty = only what is always kept), everything, minimum, cheapest, insurance suggestions, linkable accounts, warnings. 404 for non-loans; 422 for a bad `selected`.
- `PUT /mortgage-bonus/{account_id}`: terms and the whole product list (replaced). 422 for a minimum balance without an account or an unknown account. `DELETE` removes them.

## Web (`#/mortgage`)
Cards (outstanding, rate today, rate with your selection, each month with the products, cost to the end); the options table with a Keep checkbox per product (figures update without saving; "Save this selection" stores it), points, cost, what it adds now and its value for the first year and to the end, and why a product earns nothing (premium too low, balance not reached yet); a one-line advice towards the cheapest combination; the side-by-side table; the collapsible terms and products editor with buttons to add each insurance found in Bluecoins.

## Limits (stated on the page)
The bank checks the products once a year and resets the rate and payment for the next twelve months; the page holds each choice to the end. Premiums without a schedule stay as they are today (insurers may revise them at renewal). The value of the cover itself is not priced. Taxes are not modelled.

## Tests
`api/tests/domain/test_mortgage_bonus.py` (caps, conditions, the recalculated payment worked by hand, cents folded into the last payment, value of a capped product, cheapest search and ties, premiums by policy year, bundle tiers and losing the discount when a bundled policy is dropped), `api/tests/test_mortgage_bonus_api.py` (invented mortgage and insurances in a fixture backup), repository round trip, `web/src/lib/mortgageBonus.test.ts` (forms, saving a tried selection, condition notes, advice, pasted price-table rows, tiers). Verified on the author's data: the bundle discount reproduces the monthly refund the bank pays.
