from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from cartos.api.deps import get_ledger, get_plan_repository
from cartos.api.schemas import LoanOut, LoansOut, LoanTermsIn, LoanTermsOut
from cartos.domain.ledger import Ledger
from cartos.domain.plans import LoanTerms
from cartos.services.loans import WhatIfRequest, build_loans, loan_accounts
from cartos.storage.repository import PlanRepository

router = APIRouter(prefix="/loans", tags=["loans"])


@router.get("", response_model=LoansOut)
def loans(
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    extra_monthly: Annotated[Decimal, Query(ge=0, le=1_000_000)] = Decimal(0),
    lump_sum: Annotated[Decimal, Query(ge=0, le=100_000_000)] = Decimal(0),
    lump_date: Annotated[date | None, Query(description="Month of the lump sum")] = None,
    lump_lowers_payment: Annotated[
        bool, Query(description="Lower the payment instead of shortening the term")
    ] = False,
    invest_return: Annotated[
        Decimal | None,
        Query(
            ge=Decimal("-0.5"), le=Decimal("0.5"), description="Net annual return to compare with"
        ),
    ] = None,
) -> LoansOut:
    """Each loan's terms, real amortization, payoff, and the what-ifs you ask for.

    Rate and payment are inferred from the interest and payments recorded in Bluecoins unless you
    entered terms. Bluecoins' own scheduled rows are only used for the first payment and to
    flag where they disagree with the real amortization.
    """
    default_return = repo.settings().default_annual_return
    reports = build_loans(
        ledger,
        repo.loan_terms(),
        WhatIfRequest(extra_monthly, lump_sum, lump_date, lump_lowers_payment, invest_return),
        default_return,
    )
    return LoansOut(
        loans=[LoanOut.from_report(r) for r in reports], default_invest_return=default_return
    )


@router.put("/{account_id}/terms", response_model=LoanTermsOut)
def put_terms(
    account_id: int,
    body: LoanTermsIn,
    ledger: Annotated[Ledger, Depends(get_ledger)],
    repo: Annotated[PlanRepository, Depends(get_plan_repository)],
) -> LoanTermsOut:
    """Save what you know about a loan (rate, payment, maturity date, bonus terms)."""
    if account_id not in {a.id for a in loan_accounts(ledger)}:
        raise HTTPException(status_code=404, detail=f"no loan with id {account_id}")
    terms = LoanTerms(
        account_id,
        body.annual_rate,
        body.monthly_payment,
        body.unbonified_rate,
        body.insurance_monthly,
        body.maturity_date,
    )
    repo.save_loan_terms(terms)
    return LoanTermsOut.from_terms(terms)


@router.delete("/{account_id}/terms", status_code=204)
def delete_terms(
    account_id: int, repo: Annotated[PlanRepository, Depends(get_plan_repository)]
) -> Response:
    """Forget the terms of a loan: they go back to being inferred from Bluecoins."""
    repo.delete_loan_terms(account_id)
    return Response(status_code=204)
