from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.ingest.errors import BackupNotFoundError, BackupUnavailableError, InvalidBackupError
from cartos.ingest.source import BackupSource
from cartos.services.db_backup import BackupScheduler
from cartos.services.imports import LedgerStore, import_backup
from cartos.services.sources import backup_source_for
from cartos.settings import Settings, get_settings
from cartos.storage.db import Database
from cartos.storage.repository import PlanRepository


def get_backup_source(settings: Annotated[Settings, Depends(get_settings)]) -> BackupSource:
    return backup_source_for(settings)


def get_ledger_store(request: Request) -> LedgerStore:
    store: LedgerStore = request.app.state.ledger_store
    return store


def get_ledger(
    store: Annotated[LedgerStore, Depends(get_ledger_store)],
    source: Annotated[BackupSource, Depends(get_backup_source)],
) -> Ledger:
    """The current ledger, importing the backup on first use."""
    if store.current is None:
        try:
            store.current = import_backup(source)
        except BackupNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except InvalidBackupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except BackupUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return store.current.ledger


def get_classifier(settings: Annotated[Settings, Depends(get_settings)]) -> Classifier:
    return Classifier(settings.classification_rules())


def get_session(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> Iterator[Session]:
    """A session on the app database, created (and migrated) on first use."""
    database: Database | None = getattr(request.app.state, "database", None)
    if database is None:
        backup: BackupScheduler | None = getattr(request.app.state, "db_backup", None)
        database = Database(settings.app_db_path, on_change=backup.request if backup else None)
        request.app.state.database = database
    with database.session() as session:
        yield session


def get_plan_repository(session: Annotated[Session, Depends(get_session)]) -> PlanRepository:
    return PlanRepository(session)
