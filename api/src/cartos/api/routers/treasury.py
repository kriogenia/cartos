from typing import Annotated

from fastapi import APIRouter, Depends

from cartos.api.deps import get_classifier, get_ledger
from cartos.api.schemas import TreasuryOut
from cartos.domain.classification import Classifier
from cartos.domain.ledger import Ledger
from cartos.services.treasury import get_treasury
from cartos.settings import Settings, get_settings

router = APIRouter(prefix="/treasury", tags=["treasury"])


@router.get("", response_model=TreasuryOut)
def treasury(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    classifier: Annotated[Classifier, Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TreasuryOut:
    """Letras and Bonos: positions, accrued value, maturity ladder, profit and upcoming events."""
    return TreasuryOut.from_treasury(get_treasury(ledger, classifier, settings.treasury_accounts))
