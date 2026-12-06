# Open questions

1. **Loans:** `Préstamo Verde` (17,000): enter its rate (4.49%) and last-payment date (2032-12-12) on the Loans page for an estimated payment; record the real payments in Bluecoins when they start. Which day will the first charge fall on (the page assumes the 12th of December, 73 payments; a first charge in January would make it 72)?
2. **Treasury seeding:** positions come from structured notes in Bluecoins (and optionally `Dineros.xlsx`). Check the position 1.1 maturity date (2027-02-05 vs 2027-05-02).
3. **Santander fund fees:** the quarterly charges are recorded (charge dates unknown, the 20th was used). Projections use a net-of-fee return, so the sheet's VAT/daily/annual fee model is not needed unless you want fees projected separately.
4. **Saveback:** implemented as in the sheet (counts in the market-gain basis, not the investor basis). Confirm that is what you want.
5. **Monte Carlo threshold:** 12 months (implemented); the range still understates uncertainty with so little history.
6. **Chart library** (decide in M5).
7. **Drive auth** for M9 (personal OAuth client vs. service account).
8. **Snapshot timing:** the sheet records each month's value around the 1st of the next month; the app uses the true month-end value. Keep entering the value on the last day of the month (recording guide item 8) to make both agree.
9. **Vanguard November saveback:** Bluecoins has 12.50, the sheet 12.15. Which is right?
10. **Mortgage bonus:** the insurances feature (`docs/plan/10-backlog.md`) needs, per insurance, whether the bank requires it and how many points of rate it earns, plus the rate without any bonus. Until then the Loans page uses one lump "required products" cost.
11. **Taxes and valuation:** the optional after-tax view exists (set the rate under Assumptions); what rate applies to you? A manual property valuation is still not implemented. Which spending/income categories should count for the health indicators?
12. **Treasury `Taxes` rows** (4.50 on 4.0 and 3.00 on 3.2 at maturity): the app treats them as settlement differences. Are they really taxes or withholding? If the reinvestment income should stay free of the previous position's settlement difference, record that difference as its own `Taxes` row on the maturing position (position 3.2's cost would then match the sheet).
13. **Car as an asset?** The purchase is an expense and the loan a liability, so net worth dropped by about 26,000 when it was bought. Do you want the car carried as an asset with depreciation (recording guide item 10)?
14. **MiCartera schedule gap:** Bluecoins schedules no MiCartera contribution between 2026-12 and 2027-12 (it resumes at 150 a month in 2028-01); the sheet plans 1,800 for 2027. Intentional pause, or a missing reminder?
15. **Default return** for projections is 3%: change it under Assumptions if you want another starting point.
16. **Loan terms in Bluecoins descriptions?** The app cannot confirm that Bluecoins stores account descriptions in the backup. If you want to test it, add a description to an account and send/export a fresh backup; otherwise the Loans page remains the place for terms.
17. ~~**Planner assumptions:** constant salary; the current month's surplus assumed to arrive at its end; interest and returns pre-tax. Does the 3% / 2.5% TradeRepublic rate apply to the first 25,000 only (anything above earns nothing), and is that interest taxable for you? Does Santander pay anything?~~ **Answered:** TradeRepublic interest is taxed at 19%, Santander pays nothing; both are entered in the planner (tax rate per account).
18. ~~**Planner surplus:** is the suggested median (before loan payments) close to what you really have left? If your pay or spending is about to change, set the figure by hand.~~ **Answered:** about 2,050 is fine for now; change it later if needed. The 50 €/month to Vanguard is deliberate: it triggers the monthly saveback, modelled as a step bonus.
