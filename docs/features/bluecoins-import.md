# Feature: Bluecoins import (M1)

Reads a Bluecoins `.fydb` backup into an in-memory domain `Ledger`. The backup is never modified (ADR-0001).

## Use
- CLI: `cd api && uv run cartos import [--path FILE]` prints counts and per-account balances (default path: `CARTOS_BACKUP_PATH`, `../sync/bluecoins.fydb`).
- API: `POST /imports` (re)loads the backup and returns a summary; `GET /imports/latest` returns the last summary (404 before any import). Missing file gives 404, unreadable file 422, unreachable source (Drive) 503. Decimals are serialized as strings.

## Design
- `ingest/source.py`: `BackupSource` protocol; `LocalFileSource` or `GoogleDriveSource` (see `drive-sync.md`).
- `ingest/bluecoins/normalize.py`: the only place that decodes Bluecoins encodings (amounts x 1,000,000, date text, `deletedTransaction` 6 = live, `reminderTransaction` non-zero = scheduled, account and transaction type ids).
- `ingest/bluecoins/reader.py`: opens the file with `mode=ro&immutable=1` (no `-wal`/`-shm` files are created), skips placeholder accounts and deleted rows, joins categories, items and labels.
- `domain/ledger.py`: `Account`, `Transaction` (one row/leg), `Transfer` (two legs collapsed, with linked expenses such as mortgage interest), `Ledger` (balances as of a date, with or without scheduled rows).
- `domain/classification.py`: `Classifier` maps category names and the `own-contribution` label to roles (`UNREALIZED_GAIN`, `FEE`, `SAVEBACK`, ...). Names come from `ClassificationRules`, not scattered strings.
- `services/imports.py`: `import_backup()` builds the `ImportSummary`; `LedgerStore` keeps the latest import in memory.

## Tests
`api/tests/builders.py` builds anonymized backups with the real table definitions (`tests/bluecoins_schema.sql`). Covered: normalization, deleted/scheduled handling, balances, transfer pairing and linked interest, read-only guarantee (file hash unchanged, no WAL files), error cases, API and CLI.

## Verified on the real backup
Balances reproduced: Santander 5,302.72; MiCartera Moderada 6,744.30; TradeRepublic 2,817.26; Hipoteca -156,259.47; Banco de España 3,000.00; Piso 198,000.00; Efectivo 390.63; Vanguard 250.69; Splitwise 33.00; Coche -17,000.00. No unpaired transfer legs. After the author's edits: 204 transfers carry `own-contribution` and six MiCartera fee rows are present.

## Not yet
Classification is not used by any service yet (M3). The ledger is not cached by file mtime; each `POST /imports` rereads the file.
