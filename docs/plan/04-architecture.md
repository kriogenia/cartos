# Architecture

Monorepo:
```
api/        Python 3.12+, uv, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy + Alembic (app DB)
web/        TypeScript, Svelte (Vite), API client generated from OpenAPI
docs/       plan, decisions, features
sync/       local data (gitignored): bluecoins.fydb, Dineros.xlsx
docker-compose.yml  justfile  .pre-commit-config.yaml  AGENTS.md
```

## API layers (dependencies point inward)
- `domain/`: pure, Decimal-based models and calculations, no I/O: accounts, transactions, funds, treasury, loans, projections.
- `ingest/`: `BackupSource` protocol (`LocalFileSource`, `GoogleDriveSource` with a local cache; `services/sources.py` picks one from settings); `bluecoins/` reader (read-only, `normalize.py`, category/label classification via settings); optional `SpreadsheetImporter` to seed Treasury positions and assumptions from `Dineros.xlsx`.
- `storage/`: app SQLite DB (notifies after writes so `services/db_backup.py` can copy it to Drive, ADR-0011) (targets, goals, reminders, overrides, treasury positions, loan terms, assumptions); Alembic migrations.
- `services/`: overview, funds, treasury, projections, loans, goals. Orchestrate ingest + storage + domain.
- `api/routers/`: thin FastAPI routers with Pydantic schemas; OpenAPI is the contract for the web client.
- `settings.py`: backup source (local or Drive), backup path, app DB path, category mapping, Drive folder and service account key.

## Data flow
`BackupSource` -> local copy of backup -> `BluecoinsReader` -> domain ledger (in memory, cached by file mtime) -> services -> routers -> web. App DB is merged at service level (targets, overrides), never written into the backup.

## Web
Svelte + TypeScript. Pages: Overview, Funds, Treasury, Projections, Loans, Goals/Reminders. Generated client types; chart library chosen in M5.

## Deployment
The browser only talks to the web origin: the web client calls same-origin `/api/...`, which the Vite dev server (`web/vite.config.ts`) and the nginx image (`web/nginx.conf`) proxy to the API. This avoids CORS and hard-coded hosts, works through port forwarding or a remote session, and matches the NAS plan (one exposed port). `VITE_API_URL` overrides it for an API on another origin; the API still allows localhost origins on any port for direct access.

Local: `docker compose up` (app on :8080, API also on :8000). Later: NAS, with an auth plan (Tailscale or token) and a PWA for mobile (M9).
