# ADR-0010: Google Drive access through a service account

Status: accepted

Context: Bluecoins syncs its database (`bluecoins.fydb`, plus a `tracker_file`) to a folder in the author's Google Drive. Cartos should read the latest copy from there instead of a hand-downloaded file (M9), and must keep working headless on a NAS. Open question 7 asked whether to use a personal OAuth client or a service account.

Decision:
- **Service account**, read-only scope (`drive.readonly`; widened to `drive` by ADR-0011 for the app database backup, with the Bluecoins folder still shared as Viewer only). The author shares the Bluecoins folder with the service account's email; Cartos reads only what is shared. The JSON key lives in `data/` (gitignored), never in the repo. A personal OAuth client was rejected: it needs a browser sign-in, and while the Google app is in "testing" status its refresh token expires after 7 days, which breaks an unattended NAS.
- `GoogleDriveSource` implements the existing `BackupSource` protocol. It finds the named file in the configured folder, downloads it into a cache directory (`data/drive/`), and skips the download when the Drive id and md5 have not changed. The download goes to a temp file and is renamed into place, so the reader never sees a partial file. Bluecoins' copy on Drive is never modified (ADR-0001).
- When Drive cannot be reached (network, HTTP error, missing or bad key) the last cached copy is used with a logged warning; with no cache the API answers 503.
- Sync happens on reload (`POST /imports`, the CLI, or the first request after start), not on a schedule.
- Dependency: `google-auth[requests]` (Google's maintained auth library, typed) for signing service-account tokens. The Drive REST v3 calls are made directly; the heavier `google-api-python-client` is not needed.

Consequences: setting up requires a Google Cloud project with the Drive API enabled and a service account key. The app does not notice a new Bluecoins sync until something reloads the backup. The cached copy can be stale while offline; only the logs say so.
