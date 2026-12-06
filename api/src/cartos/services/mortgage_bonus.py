"""Mortgage bonus use case: the loan as it stands, the saved bonus terms, and what each choice of
products costs (docs/features/mortgage-bonus.md)."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.classification import ClassificationRules
from cartos.domain.funds import reference_date
from cartos.domain.ledger import Account, AccountKind, Ledger, TransactionKind
from cartos.domain.money import to_cents
from cartos.domain.mortgage_bonus import BonusConfig, BonusReport, LoanState, evaluate
from cartos.domain.plans import LoanTerms
from cartos.services.loans import WhatIfRequest, build_loans, loan_accounts

ZERO = Decimal(0)


class UnknownLoanError(LookupError):
    """The account is not a visible mortgage or loan."""


@dataclass(frozen=True, slots=True)
class InsuranceSuggestion:
    """A recurring insurance payment seen in Bluecoins, not yet in the product list."""

    name: str
    last_amount: Decimal
    last_date: date
    payments: int


@dataclass(frozen=True, slots=True)
class AccountChoice:
    """An account an investment product can be linked to (its balance decides eligibility)."""

    id: int
    name: str
    balance: Decimal


@dataclass(frozen=True, slots=True)
class MortgageBonusView:
    account: Account
    state: LoanState | None
    """None when the loan has no rate, payment or schedule yet (see the Loans page)."""
    payoff_date: date | None
    config: BonusConfig | None
    eligible: tuple[bool, ...]
    """Per product: does it meet its condition today."""
    report: BonusReport | None
    suggestions: tuple[InsuranceSuggestion, ...]
    accounts: tuple[AccountChoice, ...]
    warnings: tuple[str, ...]


def _loan(ledger: Ledger, account_id: int) -> Account:
    found = next((a for a in loan_accounts(ledger) if a.id == account_id), None)
    if found is None:
        raise UnknownLoanError(f"no mortgage or loan with id {account_id}")
    return found


def loan_choices(ledger: Ledger) -> list[Account]:
    """Mortgages first, then other loans."""
    return sorted(loan_accounts(ledger), key=lambda a: a.kind is not AccountKind.MORTGAGE)


def insurance_suggestions(
    ledger: Ledger, rules: ClassificationRules, known_names: Collection[str]
) -> tuple[InsuranceSuggestion, ...]:
    """One suggestion per item in the insurance category, with its latest real payment."""
    today = reference_date(ledger)
    known = {n.strip().lower() for n in known_names}
    by_item: dict[str, list[tuple[date, Decimal]]] = {}
    for t in ledger.transactions:
        if (
            t.scheduled
            or t.kind is not TransactionKind.EXPENSE
            or t.category != rules.insurance
            or (today is not None and t.date.date() > today)
        ):
            continue
        name = (t.item or t.category).strip()
        by_item.setdefault(name, []).append((t.date.date(), -t.amount))
    suggestions = [
        InsuranceSuggestion(name, to_cents(rows[-1][1]), rows[-1][0], len(rows))
        for name, rows in ((n, sorted(r)) for n, r in by_item.items())
        if name.lower() not in known
    ]
    return tuple(sorted(suggestions, key=lambda s: s.name))


def mortgage_bonus(
    ledger: Ledger,
    account_id: int,
    *,
    loan_terms: dict[int, LoanTerms],
    config: BonusConfig | None,
    rules: ClassificationRules,
    kept_ids: Collection[int] | None = None,
) -> MortgageBonusView:
    """The bonus report for one loan; ``kept_ids`` (product ids) overrides the saved selection."""
    account = _loan(ledger, account_id)
    report_by_id = {r.account.id: r for r in build_loans(ledger, loan_terms, WhatIfRequest(), ZERO)}
    loan = report_by_id[account_id]
    warnings: list[str] = []
    state: LoanState | None = None
    if (
        loan.rate is not None
        and loan.payment is not None
        and loan.first_payment is not None
        and loan.baseline is not None
        and loan.baseline.repaid
    ):
        state = LoanState(
            balance=loan.outstanding,
            current_rate=loan.rate,
            current_payment=loan.payment,
            first_payment=loan.first_payment,
            months=loan.baseline.months,
        )
    else:
        warnings.append(
            "This loan has no rate and payment yet: enter its terms on the Loans page first."
        )

    balances = {a.id: to_cents(ledger.balance(a.id)) for a in ledger.accounts}
    accounts = tuple(
        AccountChoice(a.id, a.name, balances[a.id])
        for a in ledger.accounts
        if not a.hidden and a.kind not in (AccountKind.MORTGAGE, AccountKind.LOAN)
    )
    eligible: tuple[bool, ...] = ()
    report: BonusReport | None = None
    if config is not None:
        eligible = tuple(p.earns(balances) for p in config.products)
        kept = None
        if kept_ids is not None:
            ids = set(kept_ids)
            kept = {i for i, p in enumerate(config.products) if p.id in ids}
        if state is not None:
            if config.terms.bonus_from < state.first_payment:
                warnings.append(
                    "The bonified rate already applies: the payment is recalculated from the "
                    f"next one ({state.first_payment:%Y-%m-%d})."
                )
            report = evaluate(state, config.terms, config.products, balances, kept)
    names = [p.name for p in config.products] if config else []
    return MortgageBonusView(
        account=account,
        state=state,
        payoff_date=loan.baseline.payoff_date if loan.baseline else None,
        config=config,
        eligible=eligible,
        report=report,
        suggestions=insurance_suggestions(ledger, rules, names),
        accounts=accounts,
        warnings=tuple(warnings),
    )
