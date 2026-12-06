# Feature: Google Drive sync (M9)

Two independent uses of one service account:
- **Bluecoins backup in:** reads the backup straight from the folder Bluecoins syncs to, instead of a hand-downloaded `sync/bluecoins.fydb` ([ADR-0010](../decisions/ADR-0010-drive-service-account.md)).
- **App database out:** copies `data/cartos.db` to one Drive file after every change, with a CLI restore ([ADR-0011](../decisions/ADR-0011-app-db-backup-to-drive.md)).

## Set up (one time)
1. In the [Google Cloud console](https://console.cloud.google.com/), create a project (or reuse one) and enable the **Google Drive API**.
2. Under *IAM & Admin > Service accounts*, create a service account (no roles needed). On it, *Keys > Add key > JSON*, and save the file as `data/drive-service-account.json` (gitignored; keep it private, `chmod 600`).
3. In Google Drive, open the folder where Bluecoins keeps `bluecoins.fydb`, *Share* it with the service account's email (`...@...iam.gserviceaccount.com`) as **Viewer** (never Editor: Cartos must not be able to change Bluecoins' file).
4. Copy the folder id from its URL (`https://drive.google.com/drive/folders/<id>`).
5. Configure Cartos (`api/.env` for `just api`, or the repo-root `.env` for Docker Compose):
   ```sh
   CARTOS_BACKUP_SOURCE=drive
   CARTOS_DRIVE_FOLDER_ID=<id>
   ```
6. For the app database backup: upload any small file to Drive (outside the Bluecoins folder), e.g. an empty `cartos-db.sqlite`. Share **that file** with the service account as **Editor**, copy its id from *Share > Copy link* (`https://drive.google.com/file/d/<id>/view`), and set `CARTOS_DRIVE_DB_BACKUP_FILE_ID=<id>`. Run `cd api && uv run cartos backup` once to check it works. (Cartos overwrites this file because a service account cannot create files in a personal Drive.)

## Use
- API: `POST /imports` checks Drive, downloads the file if it changed, and reloads. The first request after start does the same.
- CLI: `cd api && uv run cartos import` uses the configured source; `--path FILE` still reads a local file.
- App database: every save in the app (plans, terms, assumptions) uploads a snapshot in the background; failures are logged and do not affect the save. `cartos backup` uploads now.
- Restore: stop the API, then `cd api && uv run cartos restore`. The Drive copy is checked (SQLite integrity, migration revision) before it replaces `data/cartos.db`; the previous file is kept as `data/cartos.db.bak`. Older versions: in Drive, right-click the file > *Manage versions*, download one, and place it at `data/cartos.db`.

## Settings
| Variable | Default | Meaning |
|---|---|---|
| `CARTOS_BACKUP_SOURCE` | `local` | `local` reads `CARTOS_BACKUP_PATH`; `drive` uses Google Drive |
| `CARTOS_DRIVE_FOLDER_ID` | (empty) | Drive folder holding the backup |
| `CARTOS_DRIVE_FILE_NAME` | `bluecoins.fydb` | File name inside that folder (newest wins if there are several) |
| `CARTOS_DRIVE_CREDENTIALS_PATH` | `../data/drive-service-account.json` | Service account JSON key |
| `CARTOS_DRIVE_CACHE_DIR` | `../data/drive` | Where the downloaded copy (and its Drive id/md5 in `*.drive.json`) is kept |
| `CARTOS_DRIVE_DB_BACKUP_FILE_ID` | (empty: off) | Drive file overwritten with the app database backup |

## Errors
- File not in the folder (or folder not shared): 404.
- Drive unreachable, HTTP error, missing or invalid key, folder id not set: the cached copy is used (warning in the log); with no cache, 503.
- App database backup failures (offline, file not shared as Editor: HTTP 403/404) are logged; the next change retries. `cartos backup` / `restore` print the error and exit 1. A restore of a file that is not a Cartos database (e.g. the empty placeholder) is refused and nothing is replaced.

## Design
- `ingest/drive.py`: `GoogleDriveSource` (cache, md5 check, atomic replace, offline fallback) against a small `DriveClient` protocol.
- `ingest/drive_http.py`: `HttpDriveClient` (Drive REST v3 `files.list`, `alt=media` download, `uploadType=media` overwrite; shared drives supported) and `service_account_client()` (google-auth `AuthorizedSession`, `drive` scope limited by sharing).
- `storage/db.py`: `Database(path, on_change=...)` calls `on_change` after each commit that wrote something. `storage/snapshot.py`: consistent copy (SQLite backup API) and the restore check.
- `services/db_backup.py`: `DatabaseBackup` (backup, restore) and `BackupScheduler` (one background worker, coalesces bursts, logs failures).
- `services/sources.py`: `backup_source_for(settings)` and `database_backup_for(settings)`, used by the API and the CLI.

## Tests
`api/tests/ingest/test_drive.py`: fake Drive client for caching, change detection, fallback and partial downloads; fake HTTP session for query building, errors and streaming; key-file errors; settings factory. `tests/test_imports_api.py` covers the 503. `tests/test_db_backup.py`: write notification (and none for reads or rollbacks), backup/restore round trip, restore refusing a non-database, scheduler coalescing and failures, an API save requesting a backup, CLI commands. An autouse fixture in `conftest.py` turns Drive off, so a developer's `.env` can never make tests touch the real Drive. No test touches the network.

## Not yet
No scheduled sync; `Dineros.xlsx` is not fetched from Drive (it is only used by `scripts/verify_spreadsheet.py`).
