# Spreadsheet analysis: `sync/Dineros.xlsx`

This is the "base idea". The app must reproduce these calculations from Bluecoins data. Sheets: `Santander`, `Vanguard`, `Tesoro`, `YTY`, `Hipoteca`.

## `Santander` = Bluecoins `MiCartera Moderada` (managed fund)
Monthly rows (from 2025-07): Aporte (contribution), Comisión, Valor, Inversión (cumulative contributions), Beneficio (`Valor - Inversión`), Rentabilidad (`Beneficio / Inversión`), Variación (`Δ Beneficio`), Rent. mensual (`Variación / previous Valor`), Factor de crecimiento (`1 + monthly`), Beneficio/Rentabilidad YTD, Proyección (cumulative average monthly return).
Fee assumptions (side table): IVA 1.21, comisión fija diaria 0.1, comisión anual 0.05; fees projected for future months (formula depends on YTD gain x annual rate x VAT, and daily fixed fee x days x VAT).
Future rows project value as `(previous + contribution) x (1 + average monthly return)`.

## `Vanguard` = Bluecoins `Vanguard` (Trade Republic)
Per month: Aporte (own contribution), Saveback (broker bonus, ~12/month), Ingreso (`Aporte + Saveback`), Valor.
- **Market gain** = `Valor - Σ Ingreso`; market return = gain / Σ Ingreso.
- **Investor gain** = `Valor - Σ Aporte`; investor return = gain / Σ Aporte.
- Variación, monthly return (`Δ market gain / previous Valor`), growth factor, YTD profit/return, cumulative Aporte and Saveback, projection with fixed contribution and average saveback.

## `Tesoro` = Bluecoins `Banco de España` (Spanish treasury Letras and Bonos)
No market value. Return is realized at maturity.
Operations: Compra, Cupón, Reinversión, Reinversión parcial, Vencimiento. Columns: Fecha, Operación, Item (position id, e.g. `3.1`), Nominal, Coste, Ingreso, days since first purchase, Año, Diferencia (`Nominal - Coste + Ingreso`), Flujo de caja (`-Coste + Ingreso`), Capital pendiente (running nominal), Inversión total (running max of outstanding), Balance (running cash flow), Beneficio (`Balance + Capital pendiente`), per-position return (`(Nominal - Coste)/Nominal`), total return (`Beneficio / Inversión total`).
Side tables: positions (ID, Tipo Letras/Bonos, Duración, Cantidad, fecha compra, fecha amortización, Estado ACTIVO / VENCIDA / REINVERSION...), profit per year, active nominal by type, total years, average annual profit, annual return uplift.
Reference totals: total profit 268.96; max invested 9,000; 3.315 years span.

## `YTY`
Yearly roll-forward of the Santander fund to 2034: yearly contribution (1,400 in 2026, then 1,800), base (`previous final + contribution`), final (`base x growth factor`), growth factor from observed annual return (2025 annualized from monthly average x 12, later years YTD return), "Ren 10 años" and a geometric-mean growth factor (3.65%).

## `Hipoteca`
Principal 157,500; 30 years; TIN bonificado 2.2%; payment 598.03 (12 months); insurances yearly: home 407.41, life 423.56, health 621.96 (monthly 33.95, 35.30, 51.83); payment with insurances 719.11 (695.28 with a 23.83 bonus); total 215,290.80 without insurance, 258,878.70 with. TODO in the sheet: find when life insurance stops being worth paying.

## Cross-check with Bluecoins
- Each mortgage payment in Bluecoins is a transfer of principal to `Hipoteca` plus a linked expense (same `transferGroupID`, category `Mortgage`, item `Hipoteca`) for the interest. Together they match French amortization: principal 309.28 + interest 288.75 = 598.03 (`157,500 x 0.022/12 = 288.75`). Balance -156,259.47 after 4 payments. Insurances are not part of these entries.
- Fund balances match the sheet's latest `Valor` (the value is the broker's real, fee-net value).
- Fees: confirmed as actually charged: 8.23 (2025-10), 8.40 (2025-12), 11.13 (2026-01), 11.43 (2026-04), 12.44 (2026-07, already in Bluecoins) and 13.47 (2026-10). They were backfilled into Bluecoins with compensating `Unrealized Gain` entries. The 2026-12 sheet cell is an estimate and is not recorded.
- Treasury coupons (13.69 on 2025-05-31, 37.98 on 2026-06-01 and scheduled ones) are already in Bluecoins as `Investment Return` income on Santander (item `Cupón Bonos`), together with purchase discounts (`Beneficio Letras`), `Reinversión Letras` profits, purchase fees and taxes at maturity.
- Treasury transfers in Bluecoins move the nominal, not the real cost; the discount is booked separately as income.
- Resolved: position 1.1 (12-month Letra bought 2026-02-03) matures on 2027-02-05; the Bluecoins scheduled maturity was corrected (the sheet's position table still says 2027-05-02).
