# ADR-0011: Back up the app database to Google Drive

Status: accepted

Context: the app database (`data/cartos.db`: plans, loan and cash terms, allocation plans, assumptions) is the only data Cartos owns; everything else is derived from Bluecoins. Losing the disk (laptop or NAS) would lose it. The author asked for a copy in their Google Drive, reusing the service account from ADR-0010.

Decision:
- **Overwrite one placeholder file.** Service accounts have no storage quota, so they cannot create files in a personal (non-Workspace) Drive. They can replace the content of a file the author owns and shares with them as **Editor**, because the storage counts against the owner. The author creates the file once (any name, e.g. `cartos-db.sqlite`) and gives its id to Cartos (`CARTOS_DRIVE_DB_BACKUP_FILE_ID`). Drive's **version history** keeps earlier copies (by default 30 days or 100 versions; a version can be marked "keep forever"), so there is no rotation in Cartos.
- **Scope widens to `drive`** (from `drive.readonly`), because `drive.file` does not cover a file the author created. Access is still limited by sharing: the Bluecoins folder stays shared as Viewer, so its files remain read-only to Cartos (ADR-0001). Only the backup file is shared as Editor.
- **After each change.** Every commit on the app database that wrote something (SQLAlchemy `after_flush` / non-select `do_orm_execute`, then `after_commit`) asks a single background worker to upload. Bursts are coalesced into one upload, and a change during an upload queues one more. Failures are logged and never fail the user's save. `cartos backup` uploads on demand.
- **Consistent snapshot.** The upload is a copy made with SQLite's online backup API, never the live file.
- **Restore from the CLI only.** `cartos restore` downloads the file, checks SQLite integrity and the Alembic revision, keeps the current database as `cartos.db.bak`, then swaps the new one in. Run it with the API stopped; a newer copy is migrated on the next start.
- Sending app data to Drive is an explicit exception to "no personal data to external services": it goes only to the author's own Drive, only when configured.

Consequences: the author must create and share the placeholder file. Earlier versions are only as old as Drive's version history keeps them. Uploads use Drive's simple upload (up to 5 MB; the database is about 40 KB). A backup in flight when the process is killed is lost, but the next change uploads again.
