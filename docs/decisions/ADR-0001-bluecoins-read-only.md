# ADR-0001: Bluecoins is read-only

Status: accepted

The app only reads the Bluecoins backup and never writes to it. The user keeps entering data in Bluecoins. Consequences: the importer opens the file with `immutable=1` or on a copy; all app-owned data lives elsewhere (ADR-0002); recording improvements are suggested in `docs/plan/03-bluecoins-recording-guide.md`.
