# ADR-0002: Separate app database

Status: accepted

Targets, goals, reminders, overrides, treasury positions, loan terms and fee assumptions are stored in a small SQLite DB owned by the app (SQLAlchemy + Alembic), so re-importing a new backup never loses them. Services merge both sources at read time.

Implemented in M6: SQLite through SQLAlchemy, Alembic migrations in `api/src/cartos/storage/migrations` (applied automatically on first use), decimals stored as text. Tables so far: `account_plans`, `app_settings`. Goals and reminders (M8) will add tables the same way, with a new migration.
