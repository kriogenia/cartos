# Feature: Treasury (M4)

Letras and Bonos del Tesoro in the `Banco de España` account (`CARTOS_TREASURY_ACCOUNTS`), rebuilt from Bluecoins transactions. Nothing is stored in the app: positions are derived on every read.

## API and page
`GET /treasury` returns `summary`, `positions[]`, `upcoming[]` (scheduled rows after the latest real transaction) and `by_year[]`. Page `#/treasury`: cards, open and matured position tables, upcoming events, profit by year. `GET /overview` also returns `adjusted_net_worth` (current date only).

## How positions are read (`domain/treasury.py`, `domain/treasury_notes.py`)
Notes carry the position, one line each: `pos=3.1; type=Letras; nominal=3000; term=6m` (the legacy `(3.1) 3000€ - 6 meses` and a bare `(2.0)` also work). Dates are the transaction dates. A transaction touching two positions lists the **maturing one first, the new one second**.

| Bluecoins row | Meaning |
|---|---|
| Transfer into the treasury account | purchase of the (last) position, at nominal |
| Transfer out, one position | maturity |
| Transfer out / income row with two positions | the first matured, the second was bought (reinvestment; a partial reinvestment is the transfer of the difference) |
| Income on a Letra | discount (nominal - price), booked at purchase or reinvestment |
| Income on a Bono | coupon |
| Expense `Taxes` | settlement difference at maturity |
| Expense `Fees` | price paid above nominal |
| Scheduled rows | future maturity (the maturity date), coupons, projected profit |

The cash-side transfer leg is ignored. A maturity date always comes from a maturity row (real or scheduled), never from purchase date + term: a bond's `3y` is its original term (the 2025 bond matures in May 2028). Only when no row exists is it estimated and flagged.

## Metrics
- **Cost** = nominal - discount + premium. **Accrued value** (open positions) = cost + the share of (nominal - cost) earned linearly between purchase and maturity; matured positions are 0. **Unaccrued discount** = nominal - accrued value: what Bluecoins counts in net worth (the account holds nominal) but is not earned yet. `GET /overview` subtracts it as `adjusted_net_worth`; today it is a few euros.
- **Profit so far** (economic) = discount earned + coupons - taxes. **Realized / booked** = income minus expenses actually in Bluecoins (the discount is booked up front); **scheduled** = future rows; **projected** = both, i.e. profit if held to maturity.
- **Yield per year** of a position: simple yield to maturity including scheduled coupons. Portfolio: accrued profit per year on the time-weighted average nominal (12+ months).
- **Peak invested** = maximum outstanding nominal (a maturity and its reinvestment on the same day are not double counted).

## Known approximations
- A reinvestment income row nets the maturing position's settlement difference into the new position's discount (3.2 shows cost 1,980.93 while the sheet has 1,979.40; the 1.53 is the settlement difference on 3.1). Portfolio totals are exact; that one position is off by the difference.
- The accrued coupon between payment dates is not an asset here; coupons count when paid. Taxes rows are treated as settlement differences, not verified as taxes.
- The overview adjustment is only computed for the current date.

## Verification
Unit tests with invented numbers (`api/tests/domain/test_treasury*.py`, `api/tests/test_treasury_api.py`). On the author's data (`scripts/verify_spreadsheet.py`, both the legacy-notes and the edited backup): projected profit 268.96 and peak invested 9,000 equal the sheet's totals; six of seven position costs match the sheet to the cent (the exception above).
