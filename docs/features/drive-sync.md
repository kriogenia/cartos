# Feature: Google Drive sync (M9)

Reads the Bluecoins backup straight from the folder Bluecoins syncs to in Google Drive, instead of a hand-downloaded `sync/bluecoins.fydb`. Design and trade-offs: [ADR-0010](../decisions/ADR-0010-drive-service-account.md).

## Set up (one time)
1. In the [Google Cloud console](https://console.cloud.google.com/), create a project (or reuse one) and enable the **Google Drive API**.
2. Under *IAM & Admin > Service accounts*, create a service account (no roles needed). On it, *Keys > Add key > JSON*, and save the file as `data/drive-service-account.json` (gitignored; keep it private, `chmod 600`).
3. In Google Drive, open the folder where Bluecoins keeps `bluecoins.fydb`, *Share* it with the service account's email (`...@...iam.gserviceaccount.com`) as **Viewer**.
4. Copy the folder id from its URL (`https://drive.google.com/drive/folders/<id>`).
5. Configure Cartos (`api/.env` for `just api`, or the repo-root `.env` for Docker Compose):
   ```sh
   CARTOS_BACKUP_SOURCE=drive
   CARTOS_DRIVE_FOLDER_ID=<id>
   ```

## Use
- API: `POST /imports` checks Drive, downloads the file if it changed, and reloads. The first request after start does the same.
- CLI: `cd api && uv run cartos import` uses the configured source; `--path FILE` still reads a local file.

## Settings
| Variable | Default | Meaning |
|---|---|---|
| `CARTOS_BACKUP_SOURCE` | `local` | `local` reads `CARTOS_BACKUP_PATH`; `drive` uses Google Drive |
| `CARTOS_DRIVE_FOLDER_ID` | (empty) | Drive folder holding the backup |
| `CARTOS_DRIVE_FILE_NAME` | `bluecoins.fydb` | File name inside that folder (newest wins if there are several) |
| `CARTOS_DRIVE_CREDENTIALS_PATH` | `../data/drive-service-account.json` | Service account JSON key |
| `CARTOS_DRIVE_CACHE_DIR` | `../data/drive` | Where the downloaded copy (and its Drive id/md5 in `*.drive.json`) is kept |

## Errors
- File not in the folder (or folder not shared): 404.
- Drive unreachable, HTTP error, missing or invalid key, folder id not set: the cached copy is used (warning in the log); with no cache, 503.

## Design
- `ingest/drive.py`: `GoogleDriveSource` (cache, md5 check, atomic replace, offline fallback) against a small `DriveClient` protocol.
- `ingest/drive_http.py`: `HttpDriveClient` (Drive REST v3 `files.list` and `alt=media`, shared drives supported) and `service_account_client()` (google-auth `AuthorizedSession`, `drive.readonly`).
- `services/sources.py`: `backup_source_for(settings)`, used by the API dependency and the CLI.

## Tests
`api/tests/ingest/test_drive.py`: fake Drive client for caching, change detection, fallback and partial downloads; fake HTTP session for query building, errors and streaming; key-file errors; settings factory. `tests/test_imports_api.py` covers the 503. No test touches the network.

## Not yet
No scheduled sync; `Dineros.xlsx` is not fetched from Drive (it is only used by `scripts/verify_spreadsheet.py`).
