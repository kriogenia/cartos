from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from cartos.api.deps import get_backup_source, get_ledger_store
from cartos.api.schemas import ImportSummaryOut
from cartos.ingest.errors import BackupNotFoundError, BackupUnavailableError, InvalidBackupError
from cartos.ingest.source import BackupSource
from cartos.services.imports import LedgerStore, import_backup

router = APIRouter(prefix="/imports", tags=["imports"])


@router.post("", response_model=ImportSummaryOut)
def run_import(
    source: Annotated[BackupSource, Depends(get_backup_source)],
    store: Annotated[LedgerStore, Depends(get_ledger_store)],
) -> ImportSummaryOut:
    """(Re)load the Bluecoins backup from the configured source. The backup is never modified."""
    try:
        store.current = import_backup(source)
    except BackupNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidBackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except BackupUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return ImportSummaryOut.from_summary(store.current.summary)


@router.get("/latest", response_model=ImportSummaryOut)
def latest_import(
    store: Annotated[LedgerStore, Depends(get_ledger_store)],
) -> ImportSummaryOut:
    if store.current is None:
        raise HTTPException(status_code=404, detail="no backup imported yet")
    return ImportSummaryOut.from_summary(store.current.summary)
