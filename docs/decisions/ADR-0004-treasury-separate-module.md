# ADR-0004: Treasury is a separate module, derived from Bluecoins notes

Status: accepted (amended in M4)

Letras and Bonos (Banco de España) have no market value; return comes from the discount and coupons and is realized at maturity. They are modelled as positions (nominal, cost, dates, coupons, status) in their own module (`domain/treasury.py`), not as market-valued funds.

Original plan: app-owned positions seeded from `Dineros.xlsx`. Changed: positions are **derived on every read from structured notes on the Bluecoins transactions** (`pos=3.1; type=Letras; nominal=3000; term=6m`, one line per position, no per-position labels), so Bluecoins stays the single source of truth and there is nothing to keep in sync. The spreadsheet is only used to verify (`scripts/verify_spreadsheet.py`). Convention for rows touching two positions: the maturing one first.
