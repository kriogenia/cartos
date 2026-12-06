from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from cartos.api.deps import get_ledger, get_plan_repository
from cartos.api.schemas import BonusConfigIn, BonusLoanChoiceOut, MortgageBonusOut
from cartos.domain.ledger import Ledger
from cartos.services.mortgage_bonus import UnknownLoanError, loan_choices, mortgage_bonus
from cartos.settings import Settings, get_settings
from cartos.storage.repository import PlanRepository

router = APIRouter(prefix="/mortgage-bonus", tags=["mortgage-bonus"])


def _parse_ids(selected: str | None) -> list[int] | None:
    if selected is None:
        return None
    try:
        return [int(x) for x in selected.split(",") if x.strip()]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="selected: comma-separated ids") from exc


def _view(
    ledger: Ledger,
    repo: PlanRepository,
    settings: Settings,
    account_id: int,
    kept: list[int] | None = None,
) -> MortgageBonusOut:
    try:
        view = mortgage_bonus(
            ledger,
            account_id,
            loan_terms=repo.loan_terms(),
            config=repo.bonus_config(account_id),
            rules=settings.classification_rules(),
            kept_ids=kept,
        )
    except UnknownLoanError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return MortgageBonusOut.from_view(view)


@router.get("", response_model=list[BonusLoanChoiceOut])
def loans(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> list[BonusLoanChoiceOut]:
    """Mortgages and loans (mortgages first), and whether their bonus terms are entered."""
    return [
        BonusLoanChoiceOut(
            account_id=a.id,
            name=a.name,
            kind=a.kind.value,
            configured=repo.bonus_config(a.id) is not None,
        )
        for a in loan_choices(ledger)
    ]


@router.get("/{account_id}", response_model=MortgageBonusOut)
def get_bonus(
    account_id: int,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    selected: Annotated[
        str | None,
        Query(description="Product ids to keep, comma-separated (default: the saved selection)"),
    ] = None,
) -> MortgageBonusOut:
    """The cost of the loan for a choice of products, against keeping everything, keeping only
    what is always kept, and the cheapest combination; plus what each product is worth."""
    return _view(ledger, repo, settings, account_id, _parse_ids(selected))


@router.put("/{account_id}", response_model=MortgageBonusOut)
def put_bonus(
    account_id: int,
    body: BonusConfigIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MortgageBonusOut:
    """Save the bonus terms and the whole product list (it replaces the previous one)."""
    if account_id not in {a.id for a in loan_choices(ledger)}:
        raise HTTPException(status_code=404, detail=f"no mortgage or loan with id {account_id}")
    known = {a.id for a in ledger.accounts}
    for i, p in enumerate(body.products):
        if p.account_id is not None and p.account_id not in known:
            raise HTTPException(status_code=422, detail=f"Product {i + 1}: unknown account")
    repo.save_bonus_config(body.to_domain(account_id))
    return _view(ledger, repo, settings, account_id)


@router.delete("/{account_id}", status_code=204)
def delete_bonus(
    account_id: int, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> Response:
    if not repo.delete_bonus_config(account_id):
        raise HTTPException(status_code=404, detail="no bonus terms for this loan")
    return Response(status_code=204)
