# Bluecoins data model (as observed on `sync/bluecoins.fydb`)

Verified read-only against the author's backup. `sync/` is local data and must be gitignored.

## File
- SQLite 3 (`.fydb`), `user_version` 47. `tracker_file` is sync metadata (JSON: `tracking_id`, `txn`, `timestamp`); ignored.
- Opening in WAL mode creates empty `-shm`/`-wal` files next to the DB. The reader opens with `?mode=ro&immutable=1` (or on a temp copy) to avoid touching `sync/`.

## Encodings and quirks (normalize in ONE tested place: `ingest/bluecoins/normalize.py`)
- **Amounts**: integers x 1,000,000 (`5000000000` = 5,000.00). Convert to `Decimal`.
- **Dates**: text `YYYY-MM-DD HH:MM:SS` (some with fractional seconds). Scheduled rows reach year 2125.
- **`deletedTransaction`**: 6 = live, 5 = deleted.
- **`reminderTransaction`**: 9 = pre-generated future scheduled transaction (2,773 rows in 18 `reminderGroupID`s); NULL = real transaction.
- **`status`**: 2 on system-created rows (opening balances, transfer legs).
- Currency columns exist (`transactionCurrency`, `conversionRateNew`); all data is EUR today.

## Tables used
| Table | Use |
|---|---|
| `ACCOUNTSTABLE`, `ACCOUNTTYPETABLE`, `ACCOUNTINGGROUPTABLE` | Accounts, type (Bank, Cash, Investments, Properties, Mortgages, Loans, Virtual...), Assets/Liabilities group |
| `TRANSACTIONSTABLE` | All transactions and scheduled rows |
| `TRANSACTIONTYPETABLE` | 2 new account (opening balance), 3 expense, 4 income, 5 transfer |
| `CHILDCATEGORYTABLE`, `PARENTCATEGORYTABLE`, `CATEGORYGROUPTABLE` | Categories |
| `ITEMTABLE` | Item names (`itemID` on transactions) |
| `LABELSTABLE` | Labels per transaction (`transactionIDLabels`), e.g. `Mensual` |
Ignored in v1: budgets, pictures, SMS/notification tables, saved filters.

## Transfers
Two rows (legs) linked by `transferGroupID` / `uidPairID`, each with `accountID` and `accountPairID`. Collapse to one domain `Transfer(from, to, amount, date)`.

## Accounts observed
Santander, TradeRepublic (Bank); Efectivo (Cash); MiCartera Moderada, Vanguard, Banco de España (Investments); Piso (Property, 198,000); Hipoteca (Mortgage); Coche (Loan, 17,000); Splitwise (Virtual, shared with partner).

## Investment convention (author's)
- Contribution = transfer from a bank account into the fund account (category `(Transfer)`).
- Monthly value is set with `Unrealized Gain` (income) / `Unrealized Loss` (expense) entries so the account balance equals the real fund value.
- Fees: category `Fees`. Vanguard bonus: category `Saveback`. Realized income: `Investment Return`.
- Fund value = opening balance + contributions + gains - losses - fees + saveback.
The category mapping is configurable (settings), not hard-coded.

## Mortgage and loans
- Mortgage account opens with a negative balance (-157,500). Each payment is a **principal transfer** (309.28, 309.85, ...) plus a **linked expense** for the interest (category `Mortgage`, item `Hipoteca`, same `transferGroupID`, paid from Santander): 288.75, 288.18, ... Scheduled rows have both parts. Insurances are not recorded.
- A Bluecoins "transfer fee" is exactly this: an expense row sharing the transfer's `transferGroupID`. Collapse linked rows when reading.
- Car loan opens via a transfer (-17,000) with no repayment schedule yet.

## Verified balances (live, non-scheduled)
MiCartera 6,744.30; Vanguard 250.69; Banco de España 3,000.00 (cost basis of open positions); Hipoteca -156,259.47; Coche -17,000; Piso 198,000; Splitwise 33.00; Santander 5,302.72; TradeRepublic 2,817.26; Efectivo 390.63.
