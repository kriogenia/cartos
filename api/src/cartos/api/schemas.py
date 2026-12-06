"""Pydantic response models. Decimals are serialized as strings to keep precision."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from cartos.domain.allocation import AllocationPlan, Simulation, Step, StepKind
from cartos.domain.funds import FundSummary, PeriodRow
from cartos.domain.history import NetWorthPoint
from cartos.domain.loans import (
    Amortization,
    BreakEven,
    LoanPoint,
    PaymentRow,
    PrepayComparison,
    WhatIf,
)
from cartos.domain.money import to_cents, to_rate
from cartos.domain.mortgage_bonus import (
    BonusConfig,
    BonusGroup,
    BonusProduct,
    BonusTerms,
    BundleTier,
    Outcome,
)
from cartos.domain.overview import Overview
from cartos.domain.plans import (
    AccountPlan,
    CashTerms,
    LoanTerms,
    PlanningSettings,
    ProjectionSettings,
)
from cartos.domain.projections import Band, YearRow
from cartos.domain.treasury import (
    Position,
    Treasury,
    TreasurySummary,
    Upcoming,
    YearProfit,
)
from cartos.services.funds import FundPerformance
from cartos.services.imports import ImportSummary
from cartos.services.loans import LoanReport, ScheduleCheck
from cartos.services.mortgage_bonus import MortgageBonusView
from cartos.services.planning import AccountOption, PlanningReport, YieldRow
from cartos.services.projections import (
    FundProjection,
    PointView,
    ProjectionReport,
    ScenarioView,
    TargetAnalysis,
)


class AccountBalanceOut(BaseModel):
    id: int
    name: str
    kind: str
    group: str
    currency: str
    hidden: bool
    balance: Decimal


class ImportSummaryOut(BaseModel):
    imported_at: datetime
    source_name: str
    accounts: list[AccountBalanceOut]
    transaction_count: int
    scheduled_count: int
    skipped_deleted: int
    unpaired_transfer_legs: int
    first_date: datetime | None
    last_real_date: datetime | None

    @classmethod
    def from_summary(cls, summary: ImportSummary) -> "ImportSummaryOut":
        return cls(
            imported_at=summary.imported_at,
            source_name=summary.source_name,
            accounts=[
                AccountBalanceOut(
                    id=ab.account.id,
                    name=ab.account.name,
                    kind=ab.account.kind.value,
                    group=ab.account.group.value,
                    currency=ab.account.currency,
                    hidden=ab.account.hidden,
                    balance=ab.balance,
                )
                for ab in summary.accounts
            ],
            transaction_count=summary.transaction_count,
            scheduled_count=summary.scheduled_count,
            skipped_deleted=summary.skipped_deleted,
            unpaired_transfer_legs=summary.unpaired_transfer_legs,
            first_date=summary.first_date,
            last_real_date=summary.last_real_date,
        )


class AccountPositionOut(BaseModel):
    id: int
    name: str
    kind: str
    group: str
    currency: str
    balance: Decimal


class KindTotalOut(BaseModel):
    kind: str
    total: Decimal


class OverviewOut(BaseModel):
    as_of: datetime | None
    net_worth: Decimal
    assets_total: Decimal
    liabilities_total: Decimal
    shared_balance: Decimal
    treasury_unaccrued_discount: Decimal | None
    """Treasury discount counted in net worth but not earned yet (current date only)."""
    adjusted_net_worth: Decimal | None
    """Net worth minus the unaccrued treasury discount."""
    accounts: list[AccountPositionOut]
    by_kind: list[KindTotalOut]

    @classmethod
    def from_overview(
        cls, overview: Overview, treasury_unaccrued_discount: Decimal | None = None
    ) -> "OverviewOut":
        unaccrued = (
            None if treasury_unaccrued_discount is None else to_cents(treasury_unaccrued_discount)
        )
        adjusted = None if unaccrued is None else to_cents(overview.net_worth - unaccrued)
        return cls(
            as_of=overview.as_of,
            treasury_unaccrued_discount=(
                None
                if treasury_unaccrued_discount is None
                else to_cents(treasury_unaccrued_discount)
            ),
            adjusted_net_worth=adjusted,
            net_worth=overview.net_worth,
            assets_total=overview.assets_total,
            liabilities_total=overview.liabilities_total,
            shared_balance=overview.shared_balance,
            accounts=[
                AccountPositionOut(
                    id=p.account.id,
                    name=p.account.name,
                    kind=p.account.kind.value,
                    group=p.account.group.value,
                    currency=p.account.currency,
                    balance=p.balance,
                )
                for p in overview.accounts
            ],
            by_kind=[KindTotalOut(kind=k.kind.value, total=k.total) for k in overview.by_kind],
        )


def _rate(value: Decimal | None) -> Decimal | None:
    return None if value is None else to_rate(value)


def _cents(value: Decimal | None) -> Decimal | None:
    return None if value is None else to_cents(value)


class FundSummaryOut(BaseModel):
    id: int
    name: str
    currency: str
    months: int
    first_month: date | None
    last_month: date | None
    value: Decimal
    contributions: Decimal
    saveback: Decimal
    fees: Decimal
    market_gain: Decimal
    investor_gain: Decimal
    market_return: Decimal | None
    investor_return: Decimal | None
    twr: Decimal | None
    xirr: Decimal | None
    annualised_twr: Decimal | None
    volatility: Decimal | None
    max_drawdown: Decimal | None
    avg_monthly_contribution: Decimal
    annual_fee_rate: Decimal | None

    @classmethod
    def from_summary(cls, s: FundSummary) -> "FundSummaryOut":
        return cls(
            id=s.account.id,
            name=s.account.name,
            currency=s.account.currency,
            months=s.months,
            first_month=s.first_month,
            last_month=s.last_month,
            value=to_cents(s.value),
            contributions=to_cents(s.contributions),
            saveback=to_cents(s.saveback),
            fees=to_cents(s.fees),
            market_gain=to_cents(s.market_gain),
            investor_gain=to_cents(s.investor_gain),
            market_return=_rate(s.market_return),
            investor_return=_rate(s.investor_return),
            twr=_rate(s.twr),
            xirr=_rate(s.xirr),
            annualised_twr=_rate(s.annualised_twr),
            volatility=_rate(s.volatility),
            max_drawdown=_rate(s.max_drawdown),
            avg_monthly_contribution=to_cents(s.avg_monthly_contribution),
            annual_fee_rate=_rate(s.annual_fee_rate),
        )


class PeriodRowOut(BaseModel):
    period_start: date
    label: str
    months: int
    partial: bool
    contributions: Decimal
    saveback: Decimal
    fees: Decimal
    adjustments: Decimal
    value: Decimal
    invested: Decimal
    income: Decimal
    market_gain: Decimal
    investor_gain: Decimal
    market_return: Decimal | None
    investor_return: Decimal | None
    gain_change: Decimal
    period_return: Decimal | None
    ytd_gain: Decimal
    ytd_return: Decimal | None
    growth_index: Decimal

    @classmethod
    def from_row(cls, r: PeriodRow) -> "PeriodRowOut":
        return cls(
            period_start=r.period_start,
            label=r.label,
            months=r.months,
            partial=r.partial,
            contributions=to_cents(r.contributions),
            saveback=to_cents(r.saveback),
            fees=to_cents(r.fees),
            adjustments=to_cents(r.adjustments),
            value=to_cents(r.value),
            invested=to_cents(r.invested),
            income=to_cents(r.income),
            market_gain=to_cents(r.market_gain),
            investor_gain=to_cents(r.investor_gain),
            market_return=_rate(r.market_return),
            investor_return=_rate(r.investor_return),
            gain_change=to_cents(r.gain_change),
            period_return=_rate(r.period_return),
            ytd_gain=to_cents(r.ytd_gain),
            ytd_return=_rate(r.ytd_return),
            growth_index=to_cents(r.growth_index),
        )


class FundPerformanceOut(BaseModel):
    summary: FundSummaryOut
    period: str
    rows: list[PeriodRowOut]

    @classmethod
    def from_performance(cls, p: FundPerformance) -> "FundPerformanceOut":
        return cls(
            summary=FundSummaryOut.from_summary(p.summary),
            period=p.period.value,
            rows=[PeriodRowOut.from_row(r) for r in p.rows],
        )


class PositionOut(BaseModel):
    id: str
    type: str
    nominal: Decimal
    term_months: int | None
    bought: date | None
    matures: date | None
    matures_is_estimate: bool
    matured: bool
    reinvested_into: str | None
    discount: Decimal
    coupons: Decimal
    taxes: Decimal
    premium: Decimal
    cost: Decimal
    fraction_elapsed: Decimal
    accrued_value: Decimal
    accrued_profit: Decimal
    annual_yield: Decimal | None

    @classmethod
    def from_position(cls, p: Position) -> "PositionOut":
        return cls(
            id=p.id,
            type=p.type.value,
            nominal=to_cents(p.nominal),
            term_months=p.term_months,
            bought=p.bought,
            matures=p.matures,
            matures_is_estimate=p.matures_is_estimate,
            matured=p.matured,
            reinvested_into=p.reinvested_into,
            discount=to_cents(p.discount),
            coupons=to_cents(p.coupons),
            taxes=to_cents(p.taxes),
            premium=to_cents(p.premium),
            cost=to_cents(p.cost),
            fraction_elapsed=to_rate(p.fraction_elapsed),
            accrued_value=to_cents(p.accrued_value),
            accrued_profit=to_cents(p.accrued_profit),
            annual_yield=_rate(p.annual_yield),
        )


class TreasurySummaryOut(BaseModel):
    first_purchase: date | None
    active: int
    matured: int
    outstanding_nominal: Decimal
    accrued_value: Decimal
    unaccrued_discount: Decimal
    peak_nominal: Decimal
    average_nominal: Decimal
    realized_profit: Decimal
    scheduled_profit: Decimal
    projected_profit: Decimal
    accrued_profit: Decimal
    annual_yield: Decimal | None

    @classmethod
    def from_summary(cls, s: TreasurySummary) -> "TreasurySummaryOut":
        return cls(
            first_purchase=s.first_purchase,
            active=s.active,
            matured=s.matured,
            outstanding_nominal=to_cents(s.outstanding_nominal),
            accrued_value=to_cents(s.accrued_value),
            unaccrued_discount=to_cents(s.unaccrued_discount),
            peak_nominal=to_cents(s.peak_nominal),
            average_nominal=to_cents(s.average_nominal),
            realized_profit=to_cents(s.realized_profit),
            scheduled_profit=to_cents(s.scheduled_profit),
            projected_profit=to_cents(s.projected_profit),
            accrued_profit=to_cents(s.accrued_profit),
            annual_yield=_rate(s.annual_yield),
        )


class UpcomingOut(BaseModel):
    date: date
    kind: str
    positions: list[str]
    amount: Decimal

    @classmethod
    def from_upcoming(cls, u: Upcoming) -> "UpcomingOut":
        return cls(date=u.date, kind=u.kind, positions=list(u.positions), amount=to_cents(u.amount))


class YearProfitOut(BaseModel):
    year: int
    realized: Decimal
    scheduled: Decimal

    @classmethod
    def from_year(cls, y: YearProfit) -> "YearProfitOut":
        return cls(year=y.year, realized=to_cents(y.realized), scheduled=to_cents(y.scheduled))


class TreasuryOut(BaseModel):
    as_of: date | None
    summary: TreasurySummaryOut
    positions: list[PositionOut]
    upcoming: list[UpcomingOut]
    by_year: list[YearProfitOut]
    unresolved: list[str]

    @classmethod
    def from_treasury(cls, t: Treasury) -> "TreasuryOut":
        return cls(
            as_of=t.as_of,
            summary=TreasurySummaryOut.from_summary(t.summary),
            positions=[PositionOut.from_position(p) for p in t.positions],
            upcoming=[UpcomingOut.from_upcoming(u) for u in t.upcoming],
            by_year=[YearProfitOut.from_year(y) for y in t.by_year],
            unresolved=list(t.unresolved),
        )


class NetWorthPointOut(BaseModel):
    date: date
    assets: Decimal
    liabilities: Decimal
    net_worth: Decimal

    @classmethod
    def from_point(cls, p: NetWorthPoint) -> "NetWorthPointOut":
        return cls(
            date=p.date,
            assets=to_cents(p.assets),
            liabilities=to_cents(p.liabilities),
            net_worth=to_cents(p.net_worth),
        )


class PlanIn(BaseModel):
    """What the user intends for a fund. Omitted/null fields fall back to the defaults."""

    annual_return: Decimal | None = Field(None, ge=Decimal("-0.5"), le=Decimal("0.5"))
    monthly_contribution: Decimal | None = Field(None, ge=0, le=1_000_000)
    target_value: Decimal | None = Field(None, gt=0)
    target_date: date | None = None


class PlanOut(BaseModel):
    annual_return: Decimal | None
    monthly_contribution: Decimal | None
    target_value: Decimal | None
    target_date: date | None

    @classmethod
    def from_plan(cls, p: AccountPlan) -> "PlanOut":
        return cls(
            annual_return=p.annual_return,
            monthly_contribution=None
            if p.monthly_contribution is None
            else to_cents(p.monthly_contribution),
            target_value=None if p.target_value is None else to_cents(p.target_value),
            target_date=p.target_date,
        )


class ProjectionSettingsIn(BaseModel):
    default_annual_return: Decimal = Field(ge=Decimal("-0.5"), le=Decimal("0.5"))
    scenario_spread: Decimal = Field(ge=0, le=Decimal("0.5"))
    inflation: Decimal = Field(ge=Decimal("-0.1"), le=Decimal("0.5"))
    tax_rate: Decimal = Field(ge=0, le=Decimal("0.6"))

    def to_domain(self) -> ProjectionSettings:
        return ProjectionSettings(
            self.default_annual_return, self.scenario_spread, self.inflation, self.tax_rate
        )


class ProjectionSettingsOut(BaseModel):
    default_annual_return: Decimal
    scenario_spread: Decimal
    inflation: Decimal
    tax_rate: Decimal

    @classmethod
    def from_settings(cls, s: ProjectionSettings) -> "ProjectionSettingsOut":
        return cls(
            default_annual_return=s.default_annual_return,
            scenario_spread=s.scenario_spread,
            inflation=s.inflation,
            tax_rate=s.tax_rate,
        )


class PointOut(BaseModel):
    date: date
    months: int
    contribution: Decimal
    invested: Decimal
    value: Decimal
    real_value: Decimal
    after_tax_value: Decimal
    real_after_tax_value: Decimal

    @classmethod
    def from_point(cls, p: PointView) -> "PointOut":
        return cls(
            date=p.date,
            months=p.months,
            contribution=to_cents(p.contribution),
            invested=to_cents(p.invested),
            value=to_cents(p.value),
            real_value=to_cents(p.real_value),
            after_tax_value=to_cents(p.after_tax_value),
            real_after_tax_value=to_cents(p.real_after_tax_value),
        )


class ScenarioOut(BaseModel):
    name: str
    annual_return: Decimal | None
    points: list[PointOut]

    @classmethod
    def from_view(cls, s: ScenarioView) -> "ScenarioOut":
        return cls(
            name=s.name,
            annual_return=s.annual_return,
            points=[PointOut.from_point(p) for p in s.points],
        )


class YearRowOut(BaseModel):
    year: int
    contributions: Decimal
    start_value: Decimal
    end_value: Decimal
    gain: Decimal
    end_invested: Decimal

    @classmethod
    def from_row(cls, r: YearRow) -> "YearRowOut":
        return cls(
            year=r.year,
            contributions=to_cents(r.contributions),
            start_value=to_cents(r.start_value),
            end_value=to_cents(r.end_value),
            gain=to_cents(r.gain),
            end_invested=to_cents(r.end_invested),
        )


class TargetOut(BaseModel):
    target_value: Decimal
    target_date: date | None
    months_to_target: dict[str, int | None]
    required_monthly: Decimal | None

    @classmethod
    def from_target(cls, t: TargetAnalysis) -> "TargetOut":
        return cls(
            target_value=to_cents(t.target_value),
            target_date=t.target_date,
            months_to_target=dict(t.months_to_target),
            required_monthly=_cents(t.required_monthly),
        )


class BandOut(BaseModel):
    months: int
    p10: Decimal
    p50: Decimal
    p90: Decimal

    @classmethod
    def from_band(cls, b: Band) -> "BandOut":
        return cls(months=b.months, p10=b.p10, p50=b.p50, p90=b.p90)


class FundProjectionOut(BaseModel):
    id: int
    name: str
    value: Decimal
    invested: Decimal
    history_months: int
    observed_annualised_return: Decimal | None
    """The fund's own annualised time-weighted return: a reference, not the assumption."""
    annual_return: Decimal
    return_is_default: bool
    contribution_source: str
    plan: PlanOut | None
    scenarios: list[ScenarioOut]
    yearly: list[YearRowOut]
    target: TargetOut | None
    bands: list[BandOut] | None

    @classmethod
    def from_projection(cls, p: FundProjection) -> "FundProjectionOut":
        return cls(
            id=p.summary.account.id,
            name=p.summary.account.name,
            value=to_cents(p.summary.value),
            invested=to_cents(p.summary.contributions),
            history_months=p.summary.months,
            observed_annualised_return=_rate(p.summary.annualised_twr),
            annual_return=p.annual_return,
            return_is_default=p.return_is_default,
            contribution_source=p.contribution_source,
            plan=None if p.plan is None else PlanOut.from_plan(p.plan),
            scenarios=[ScenarioOut.from_view(s) for s in p.scenarios],
            yearly=[YearRowOut.from_row(r) for r in p.yearly],
            target=None if p.target is None else TargetOut.from_target(p.target),
            bands=None if p.bands is None else [BandOut.from_band(b) for b in p.bands],
        )


class ProjectionsOut(BaseModel):
    as_of: date | None
    horizon_years: int
    settings: ProjectionSettingsOut
    funds: list[FundProjectionOut]
    total: list[ScenarioOut]

    @classmethod
    def from_report(cls, r: ProjectionReport) -> "ProjectionsOut":
        return cls(
            as_of=r.as_of,
            horizon_years=r.horizon_years,
            settings=ProjectionSettingsOut.from_settings(r.settings),
            funds=[FundProjectionOut.from_projection(f) for f in r.funds],
            total=[ScenarioOut.from_view(s) for s in r.total],
        )


class PaymentRowOut(BaseModel):
    number: int
    date: date
    interest: Decimal
    principal: Decimal
    extra: Decimal
    balance: Decimal

    @classmethod
    def from_row(cls, r: PaymentRow) -> "PaymentRowOut":
        return cls(
            number=r.number,
            date=r.date,
            interest=to_cents(r.interest),
            principal=to_cents(r.principal),
            extra=to_cents(r.extra),
            balance=to_cents(r.balance),
        )


class AmortizationOut(BaseModel):
    months: int
    payoff_date: date | None
    total_interest: Decimal
    total_paid: Decimal
    repaid: bool
    rows: list[PaymentRowOut]

    @classmethod
    def from_amortization(cls, a: Amortization) -> "AmortizationOut":
        return cls(
            months=a.months,
            payoff_date=a.payoff_date,
            total_interest=to_cents(a.total_interest),
            total_paid=to_cents(a.total_paid),
            repaid=a.repaid,
            rows=[PaymentRowOut.from_row(r) for r in a.rows],
        )


class WhatIfOut(BaseModel):
    scenario: AmortizationOut
    months_saved: int
    interest_saved: Decimal
    payment_after: Decimal | None

    @classmethod
    def from_what_if(cls, w: WhatIf) -> "WhatIfOut":
        return cls(
            scenario=AmortizationOut.from_amortization(w.scenario),
            months_saved=w.months_saved,
            interest_saved=to_cents(w.interest_saved),
            payment_after=_cents(w.payment_after),
        )


class PrepayOut(BaseModel):
    months: int
    budget: Decimal
    prepay_pot: Decimal
    invest_pot: Decimal
    advantage_of_investing: Decimal

    @classmethod
    def from_comparison(cls, c: PrepayComparison) -> "PrepayOut":
        return cls(
            months=c.months,
            budget=to_cents(c.budget),
            prepay_pot=to_cents(c.prepay_pot),
            invest_pot=to_cents(c.invest_pot),
            advantage_of_investing=to_cents(c.advantage_of_investing),
        )


class YearlySavingOut(BaseModel):
    year: int
    interest_saved: Decimal
    cost: Decimal


class BreakEvenOut(BaseModel):
    saving_now: Decimal
    monthly_cost: Decimal
    first_unprofitable: date | None
    total_net_until: Decimal
    yearly: list[YearlySavingOut]

    @classmethod
    def from_break_even(cls, b: BreakEven) -> "BreakEvenOut":
        return cls(
            saving_now=to_cents(b.saving_now),
            monthly_cost=to_cents(b.monthly_cost),
            first_unprofitable=b.first_unprofitable,
            total_net_until=to_cents(b.total_net_until),
            yearly=[
                YearlySavingOut(
                    year=y.year, interest_saved=to_cents(y.interest_saved), cost=to_cents(y.cost)
                )
                for y in b.yearly
            ],
        )


class ScheduleOut(BaseModel):
    payments: int
    last_date: date
    principal_total: Decimal
    unpaid_at_end: Decimal
    flat_split: bool

    @classmethod
    def from_check(cls, c: ScheduleCheck) -> "ScheduleOut":
        return cls(
            payments=c.payments,
            last_date=c.last_date,
            principal_total=to_cents(c.principal_total),
            unpaid_at_end=to_cents(c.unpaid_at_end),
            flat_split=c.flat_split,
        )


class LoanTermsIn(BaseModel):
    """What you know about a loan. Empty fields are inferred from Bluecoins."""

    annual_rate: Decimal | None = Field(None, ge=0, le=Decimal("0.3"))
    monthly_payment: Decimal | None = Field(None, gt=0, le=10_000_000)
    unbonified_rate: Decimal | None = Field(None, ge=0, le=Decimal("0.3"))
    insurance_monthly: Decimal | None = Field(None, ge=0, le=1_000_000)
    maturity_date: date | None = None


class LoanTermsOut(BaseModel):
    annual_rate: Decimal | None
    monthly_payment: Decimal | None
    unbonified_rate: Decimal | None
    insurance_monthly: Decimal | None
    maturity_date: date | None

    @classmethod
    def from_terms(cls, t: LoanTerms) -> "LoanTermsOut":
        return cls(
            annual_rate=t.annual_rate,
            monthly_payment=_cents(t.monthly_payment),
            unbonified_rate=t.unbonified_rate,
            insurance_monthly=_cents(t.insurance_monthly),
            maturity_date=t.maturity_date,
        )


class LoanPointOut(BaseModel):
    date: date
    balance: Decimal
    principal_paid: Decimal
    interest_paid: Decimal

    @classmethod
    def from_point(cls, p: LoanPoint) -> "LoanPointOut":
        return cls(
            date=p.date,
            balance=p.balance,
            principal_paid=p.principal_paid,
            interest_paid=p.interest_paid,
        )


class LoanOut(BaseModel):
    id: int
    name: str
    kind: str
    outstanding: Decimal
    rate: Decimal | None
    rate_source: str | None
    payment: Decimal | None
    payment_source: str | None
    first_payment: date | None
    baseline: AmortizationOut | None
    what_if: WhatIfOut | None
    prepay: PrepayOut | None
    break_even: BreakEvenOut | None
    schedule: ScheduleOut | None
    terms: LoanTermsOut | None
    warnings: list[str]
    history: list[LoanPointOut]
    """Month-end balance and cumulative paid amounts since the loan was opened."""
    original: Decimal
    """Principal at the start: owed now plus principal already repaid."""
    principal_paid: Decimal
    interest_paid: Decimal

    @classmethod
    def from_report(cls, r: LoanReport) -> "LoanOut":
        return cls(
            id=r.account.id,
            name=r.account.name,
            kind=r.account.kind.value,
            outstanding=to_cents(r.outstanding),
            rate=r.rate,
            rate_source=r.rate_source,
            payment=_cents(r.payment),
            payment_source=r.payment_source,
            first_payment=r.first_payment,
            baseline=None if r.baseline is None else AmortizationOut.from_amortization(r.baseline),
            what_if=None if r.what_if is None else WhatIfOut.from_what_if(r.what_if),
            prepay=None if r.prepay is None else PrepayOut.from_comparison(r.prepay),
            break_even=None if r.break_even is None else BreakEvenOut.from_break_even(r.break_even),
            schedule=None if r.schedule is None else ScheduleOut.from_check(r.schedule),
            terms=None if r.terms is None else LoanTermsOut.from_terms(r.terms),
            warnings=list(r.warnings),
            history=[LoanPointOut.from_point(p) for p in r.history],
            original=r.original,
            principal_paid=r.principal_paid,
            interest_paid=r.interest_paid,
        )


class LoansOut(BaseModel):
    loans: list[LoanOut]
    default_invest_return: Decimal
    """The net annual return used to compare prepaying with investing, unless overridden."""


class StepIn(BaseModel):
    kind: Literal["fixed", "min_balance", "loan", "rest", "transfer", "inflow"]
    account_id: int
    """Where the money goes (for a ``transfer``, the destination)."""
    amount: Decimal | None = Field(None, ge=0, le=100_000_000)
    """``fixed``: the monthly amount; ``min_balance``: the target balance."""
    bonus: Decimal | None = Field(None, ge=0, le=1_000_000)
    """``fixed`` only: credited each month the step gets its full amount (e.g. a saveback)."""
    source_id: int | None = None
    """``transfer`` only: the cash account or fund the money is taken from."""
    start: date | None = None
    """``transfer``: the month it happens (the first month when empty); ``inflow``: when the
    money arrives."""
    backup_id: int | None = None
    """``transfer``/``inflow``: a cash account or fund for what a loan destination cannot take."""
    note: str | None = Field(None, max_length=200)
    """Your own note on the step (why, what it is for). Blank is stored as no note."""

    def to_domain(self) -> Step:
        return Step(
            StepKind(self.kind),
            self.account_id,
            self.amount,
            self.bonus,
            self.source_id,
            self.start,
            self.backup_id,
            (self.note or "").strip() or None,
        )


class AllocationPlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    steps: list[StepIn] = Field(max_length=30)

    def to_domain(self, plan_id: int | None = None) -> AllocationPlan:
        return AllocationPlan(self.name.strip(), tuple(s.to_domain() for s in self.steps), plan_id)


class StepOut(BaseModel):
    kind: str
    account_id: int
    account_name: str
    amount: Decimal | None
    bonus: Decimal | None = None
    source_id: int | None = None
    source_name: str | None = None
    start: date | None = None
    backup_id: int | None = None
    backup_name: str | None = None
    note: str | None = None


class PlanDefOut(BaseModel):
    id: int
    name: str
    steps: list[StepOut]


class PlanningSettingsIn(BaseModel):
    """Only the fields you send change; send ``active_plan_id: null`` to follow no plan."""

    monthly_surplus: Decimal | None = Field(None, ge=0, le=1_000_000)
    active_plan_id: int | None = None


class PlanningSettingsOut(BaseModel):
    monthly_surplus: Decimal
    active_plan_id: int | None
    """The plan you follow (``null``: the overview uses the best-ranked plan)."""

    @classmethod
    def from_settings(cls, s: PlanningSettings) -> "PlanningSettingsOut":
        return cls(monthly_surplus=to_cents(s.monthly_surplus), active_plan_id=s.active_plan_id)


class CashTermsIn(BaseModel):
    """Interest on a cash account: today's rate, maybe another from a date, maybe a cap."""

    rate: Decimal = Field(ge=0, le=Decimal("0.3"))
    next_rate: Decimal | None = Field(None, ge=0, le=Decimal("0.3"))
    next_rate_date: date | None = None
    cap: Decimal | None = Field(None, gt=0, le=100_000_000)
    tax_rate: Decimal = Field(Decimal(0), ge=0, le=Decimal("0.6"))
    """Share of the interest paid as tax (for example 0.19); credited net of it."""

    @model_validator(mode="after")
    def _both_or_neither(self) -> "CashTermsIn":
        if (self.next_rate is None) != (self.next_rate_date is None):
            raise ValueError("next_rate and next_rate_date go together")
        return self


class CashTermsOut(BaseModel):
    account_id: int
    account_name: str
    rate: Decimal
    next_rate: Decimal | None
    next_rate_date: date | None
    cap: Decimal | None
    tax_rate: Decimal

    @classmethod
    def from_terms(cls, t: CashTerms, name: str) -> "CashTermsOut":
        return cls(
            account_id=t.account_id,
            account_name=name,
            rate=t.rate,
            next_rate=t.next_rate,
            next_rate_date=t.next_rate_date,
            cap=_cents(t.cap),
            tax_rate=t.tax_rate,
        )


class AccountOptionOut(BaseModel):
    id: int
    name: str
    kind: str
    balance: Decimal
    rate: Decimal | None
    usable: bool
    note: str | None
    suggested_bonus: Decimal | None
    """Typical monthly saveback received lately: a bonus a fixed step can claim."""
    history_return: Decimal | None
    """A fund's own time-weighted return per year so far (needs a year of history)."""
    history_months: int

    @classmethod
    def from_option(cls, o: AccountOption) -> "AccountOptionOut":
        return cls(
            id=o.id,
            name=o.name,
            kind=o.kind,
            balance=to_cents(o.balance),
            rate=_rate(o.rate),
            usable=o.usable,
            note=o.note,
            suggested_bonus=_cents(o.suggested_bonus),
            history_return=_rate(o.history_return),
            history_months=o.history_months,
        )


class YieldRowOut(BaseModel):
    account_id: int
    name: str
    kind: str
    rate: Decimal
    next_rate: Decimal | None
    next_date: date | None
    cap: Decimal | None
    certain: bool
    net_rate: Decimal
    net_next_rate: Decimal | None
    bonus: Decimal | None
    history_return: Decimal | None
    """For a fund: what it actually returned per year so far, to set beside the assumption."""
    history_months: int

    @classmethod
    def from_row(cls, y: YieldRow) -> "YieldRowOut":
        return cls(
            account_id=y.option.id,
            name=y.option.name,
            kind=y.option.kind,
            rate=y.rate,
            next_rate=y.next_rate,
            next_date=y.next_date,
            cap=_cents(y.cap),
            certain=y.certain,
            net_rate=to_rate(y.net_rate),
            net_next_rate=_rate(y.net_next_rate),
            bonus=_cents(y.bonus),
            history_return=_rate(y.option.history_return),
            history_months=y.option.history_months,
        )


class RegularPaymentOut(BaseModel):
    name: str
    payment: Decimal


class SuggestionOut(BaseModel):
    amount: Decimal | None
    months_used: int


class MonthOut(BaseModel):
    date: date
    wealth: Decimal
    balances: dict[int, Decimal]
    allocations: list[Decimal]
    unallocated: Decimal
    interest_earned: Decimal
    loan_interest: Decimal
    regular_payments: Decimal
    shortfall: Decimal
    loan_interests: dict[int, Decimal]
    """Interest each loan charged this month (loans not charged are absent)."""
    inflows: Decimal
    """Money that arrived from outside this month (inflow steps)."""


class LoanPayoffOut(BaseModel):
    account_id: int
    name: str
    payoff: date | None


class PlanTargetOut(BaseModel):
    step_index: int
    account_name: str
    target: Decimal
    reached: date | None


class PlanSummaryOut(BaseModel):
    final_wealth: Decimal
    after_tax_wealth: Decimal
    """Final wealth minus the tax a sale of every fund would trigger (equal when no rate is set)."""
    bonuses: Decimal
    """Total of the step bonuses (such as saveback) received over the horizon."""
    taxes_paid: Decimal
    inflows: Decimal
    """Money that arrives from outside (inflow steps); plans are ranked without it."""
    """Tax paid on the gains of funds sold by transfer steps."""
    rank: int
    delta_vs_best: Decimal
    gain_vs_reference: Decimal
    interest_earned: Decimal
    loan_interest: Decimal
    loan_payoffs: list[LoanPayoffOut]
    targets: list[PlanTargetOut]
    contributed: list[Decimal]
    """Total each step moved over the horizon (same order as the steps)."""


class PlanResultOut(BaseModel):
    id: int | None
    name: str
    steps: list[StepOut]
    summary: PlanSummaryOut
    months: list[MonthOut]
    warnings: list[str]


def _plan_result(
    plan: AllocationPlan,
    sim: Simulation,
    rank: int,
    delta: Decimal,
    gain: Decimal,
    gains_tax_rate: Decimal,
) -> PlanResultOut:
    names = sim.universe.names()
    steps = [
        StepOut(
            kind=s.kind.value,
            account_id=s.account_id,
            account_name=names.get(s.account_id, "unknown account"),
            amount=_cents(s.amount),
            bonus=_cents(s.bonus),
            source_id=s.source_id,
            source_name=None if s.source_id is None else names.get(s.source_id, "unknown account"),
            start=s.start,
            backup_id=s.backup_id,
            backup_name=None if s.backup_id is None else names.get(s.backup_id, "unknown account"),
            note=s.note,
        )
        for s in plan.steps
    ]
    targets = [
        PlanTargetOut(
            step_index=i,
            account_name=names.get(plan.steps[i].account_id, "unknown account"),
            target=to_cents(plan.steps[i].amount or Decimal(0)),
            reached=when,
        )
        for i, when in sim.target_reached.items()
    ]
    return PlanResultOut(
        id=plan.id,
        name=plan.name,
        steps=steps,
        summary=PlanSummaryOut(
            final_wealth=to_cents(sim.final_wealth),
            after_tax_wealth=to_cents(sim.after_tax_wealth(gains_tax_rate)),
            bonuses=to_cents(sim.total_bonus),
            taxes_paid=to_cents(sim.total_taxes),
            inflows=to_cents(sim.total_inflows),
            rank=rank,
            delta_vs_best=to_cents(delta),
            gain_vs_reference=to_cents(gain),
            interest_earned=to_cents(sim.total_interest_earned),
            loan_interest=to_cents(sim.total_loan_interest),
            loan_payoffs=[
                LoanPayoffOut(account_id=i, name=names[i], payoff=when)
                for i, when in sim.loan_payoff.items()
            ],
            targets=targets,
            contributed=[to_cents(sim.contributed(i)) for i in range(len(plan.steps))],
        ),
        months=[
            MonthOut(
                date=m.month,
                wealth=to_cents(w),
                balances={i: to_cents(b) for i, b in m.balances.items()},
                allocations=[to_cents(a) for a in m.allocations],
                unallocated=to_cents(m.unallocated),
                interest_earned=to_cents(m.interest_earned),
                loan_interest=to_cents(m.loan_interest),
                regular_payments=to_cents(m.regular_payments),
                shortfall=to_cents(m.shortfall),
                loan_interests={i: to_cents(v) for i, v in m.loan_interests.items()},
                inflows=to_cents(m.inflows),
            )
            for m, w in zip(sim.months, sim.wealth, strict=True)
        ],
        warnings=list(sim.warnings),
    )


class PlanningOut(BaseModel):
    as_of: date | None
    start: date | None
    horizon_years: int
    settings: PlanningSettingsOut
    suggestion: SuggestionOut
    options: list[AccountOptionOut]
    cash_terms: list[CashTermsOut]
    regular_payments: list[RegularPaymentOut]
    yields: list[YieldRowOut]
    plans: list[PlanResultOut]
    reference: PlanResultOut | None
    gains_tax_rate: Decimal
    """Tax on fund gains used for the ranking (set on the Projections page; 0 = pre-tax)."""
    warnings: list[str]

    @classmethod
    def from_report(cls, r: PlanningReport) -> "PlanningOut":
        names = {o.id: o.name for o in r.options}
        reference = (
            None
            if r.reference is None
            else _plan_result(
                r.reference.plan, r.reference, 0, Decimal(0), Decimal(0), r.gains_tax_rate
            )
        )
        return cls(
            as_of=r.as_of,
            start=r.start,
            horizon_years=r.horizon_years,
            settings=PlanningSettingsOut.from_settings(r.settings),
            suggestion=SuggestionOut(
                amount=_cents(r.suggestion.amount), months_used=r.suggestion.months_used
            ),
            options=[AccountOptionOut.from_option(o) for o in r.options],
            cash_terms=[
                CashTermsOut.from_terms(t, names.get(t.account_id, "unknown account"))
                for t in r.cash_terms
            ],
            regular_payments=[
                RegularPaymentOut(name=n, payment=to_cents(p)) for n, p in r.regular_payments
            ],
            yields=[YieldRowOut.from_row(y) for y in r.yields],
            plans=[
                _plan_result(
                    p.plan,
                    p.simulation,
                    p.rank,
                    p.delta_vs_best,
                    p.gain_vs_reference,
                    r.gains_tax_rate,
                )
                for p in r.plans
            ],
            reference=reference,
            gains_tax_rate=r.gains_tax_rate,
            warnings=list(r.warnings),
        )


# --- mortgage bonus ------------------------------------------------------------------------

BonusGroupName = Literal["income", "insurance", "investment"]
_POINTS = Field(ge=0, le=Decimal("0.05"))


class BundleTierIn(BaseModel):
    from_total: Decimal = Field(ge=0, le=10_000_000)
    """Combined yearly premium (inclusive) from which this discount applies."""
    discount: Decimal = Field(ge=0, le=1)
    """A fraction: 0.03 is 3%."""


class PremiumIn(BaseModel):
    year: int = Field(ge=1900, le=2200)
    """The year the policy year starts."""
    amount: Decimal = Field(ge=0, le=1_000_000)


class BonusTermsIn(BaseModel):
    """From the loan contract. Rates and points are fractions: 0.032 is 3.20%, 0.002 is 0.20."""

    base_rate: Decimal = Field(ge=0, le=Decimal("0.3"))
    """Rate with no bonus at all."""
    bonus_from: date
    """Date of the first payment charged at the bonified rate."""
    total_cap: Decimal = _POINTS
    income_cap: Decimal | None = Field(None, ge=0, le=Decimal("0.05"))
    insurance_cap: Decimal | None = Field(None, ge=0, le=Decimal("0.05"))
    investment_cap: Decimal | None = Field(None, ge=0, le=Decimal("0.05"))
    bundle_tiers: list[BundleTierIn] = Field(default_factory=list, max_length=20)
    """Discount on the kept bundled products by their combined yearly premium."""
    bundle_min_policies: int = Field(2, ge=1, le=20)


class BonusProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    group: BonusGroupName
    points: Decimal = _POINTS
    annual_cost: Decimal = Field(Decimal(0), ge=0, le=1_000_000)
    """What it costs a year while kept."""
    cost_if_dropped: Decimal = Field(Decimal(0), ge=0, le=1_000_000)
    """What you would still pay a year without it (e.g. cover bought elsewhere)."""
    always: bool = False
    selected: bool = True
    min_premium: Decimal | None = Field(None, ge=0, le=1_000_000)
    """Earns points only if the yearly premium is above this."""
    account_id: int | None = None
    min_balance: Decimal | None = Field(None, ge=0, le=100_000_000)
    """Earns points only while ``account_id`` holds at least this."""
    bundled: bool = False
    """Counts towards the bundle discount while kept."""
    renewal_date: date | None = None
    """When a policy year starts (month and day); needed for ``premiums``."""
    premiums: list[PremiumIn] = Field(default_factory=list, max_length=80)
    """Yearly premium by policy year, e.g. a life policy's price table."""

    @model_validator(mode="after")
    def _consistent(self) -> "BonusProductIn":
        if self.min_balance is not None and self.account_id is None:
            raise ValueError("a minimum balance needs the account it applies to")
        if self.premiums and self.renewal_date is None:
            raise ValueError("a premium schedule needs the renewal date")
        years = [p.year for p in self.premiums]
        if len(years) != len(set(years)):
            raise ValueError("each policy year can appear only once in the premium schedule")
        return self


class BonusConfigIn(BaseModel):
    terms: BonusTermsIn
    products: list[BonusProductIn] = Field(max_length=15)

    def to_domain(self, account_id: int) -> BonusConfig:
        t = self.terms
        caps = {
            group: cap
            for group, cap in (
                (BonusGroup.INCOME, t.income_cap),
                (BonusGroup.INSURANCE, t.insurance_cap),
                (BonusGroup.INVESTMENT, t.investment_cap),
            )
            if cap is not None
        }
        return BonusConfig(
            account_id=account_id,
            terms=BonusTerms(
                t.base_rate,
                t.bonus_from,
                t.total_cap,
                caps,
                tuple(BundleTier(x.from_total, x.discount) for x in t.bundle_tiers),
                t.bundle_min_policies,
            ),
            products=tuple(
                BonusProduct(
                    name=p.name.strip(),
                    group=BonusGroup(p.group),
                    points=p.points,
                    annual_cost=p.annual_cost,
                    cost_if_dropped=p.cost_if_dropped,
                    always=p.always,
                    selected=p.selected,
                    min_premium=p.min_premium,
                    account_id=p.account_id,
                    min_balance=p.min_balance,
                    bundled=p.bundled,
                    renewal=p.renewal_date,
                    premiums=tuple(sorted((x.year, x.amount) for x in p.premiums)),
                )
                for p in self.products
            ),
        )


class BonusTermsOut(BonusTermsIn):
    @classmethod
    def from_terms(cls, t: BonusTerms) -> "BonusTermsOut":
        return cls(
            base_rate=t.base_rate,
            bonus_from=t.bonus_from,
            total_cap=t.total_cap,
            income_cap=t.group_caps.get(BonusGroup.INCOME),
            insurance_cap=t.group_caps.get(BonusGroup.INSURANCE),
            investment_cap=t.group_caps.get(BonusGroup.INVESTMENT),
            bundle_tiers=[
                BundleTierIn(from_total=x.from_total, discount=x.discount) for x in t.bundle_tiers
            ],
            bundle_min_policies=t.bundle_min_policies,
        )


class ProductValueOut(BaseModel):
    points_added: Decimal
    """Points it adds to the selection after the caps (0: the cap is already reached)."""
    value_first_year: Decimal
    """Dropping it minus keeping it, first year at the bonified rate (positive: worth keeping)."""
    value_to_end: Decimal


class BonusProductOut(BonusProductIn):
    id: int
    eligible: bool
    """Meets its condition today (premium above the minimum, balance at least the minimum)."""
    value: ProductValueOut | None
    """What keeping it is worth given the rest of the selection (None if always kept)."""


class BonusOutcomeOut(BaseModel):
    kept: list[int]
    """Product ids kept."""
    points: Decimal
    rate: Decimal
    payment: Decimal
    products_monthly: Decimal
    monthly_total: Decimal
    """Payment plus what the products cost a month."""
    interest_to_end: Decimal
    products_to_end: Decimal
    """Net of the bundle discount."""
    discount_to_end: Decimal
    total_to_end: Decimal
    first_year_interest: Decimal
    first_year_products: Decimal
    first_year_total: Decimal
    payoff_date: date | None

    @classmethod
    def from_outcome(cls, o: Outcome, ids: list[int]) -> "BonusOutcomeOut":
        return cls(
            kept=[ids[i] for i in o.kept],
            points=to_rate(o.points),
            rate=to_rate(o.rate),
            payment=to_cents(o.payment),
            products_monthly=to_cents(o.products_monthly),
            monthly_total=to_cents(o.payment + o.products_monthly),
            interest_to_end=to_cents(o.interest_to_end),
            products_to_end=to_cents(o.products_to_end),
            discount_to_end=to_cents(o.discount_to_end),
            total_to_end=to_cents(o.total_to_end),
            first_year_interest=to_cents(o.first_year_interest),
            first_year_products=to_cents(o.first_year_products),
            first_year_total=to_cents(o.first_year_total),
            payoff_date=o.payoff_date,
        )


class BonusLoanOut(BaseModel):
    balance: Decimal
    current_rate: Decimal
    current_payment: Decimal
    next_payment: date
    payments_left: int
    payoff_date: date | None


class InsuranceSuggestionOut(BaseModel):
    name: str
    last_amount: Decimal
    last_date: date
    payments: int


class AccountChoiceOut(BaseModel):
    id: int
    name: str
    balance: Decimal


class MortgageBonusOut(BaseModel):
    account_id: int
    name: str
    loan: BonusLoanOut | None
    terms: BonusTermsOut | None
    """None until the bonus terms are entered."""
    products: list[BonusProductOut]
    selection: BonusOutcomeOut | None
    everything: BonusOutcomeOut | None
    minimum: BonusOutcomeOut | None
    """Only the products that are always kept."""
    cheapest: BonusOutcomeOut | None
    """Lowest total cost to the end over every combination."""
    suggestions: list[InsuranceSuggestionOut]
    accounts: list[AccountChoiceOut]
    warnings: list[str]

    @classmethod
    def from_view(cls, v: MortgageBonusView) -> "MortgageBonusOut":
        config, report = v.config, v.report
        products = config.products if config else ()
        ids = [p.id or 0 for p in products]
        values = {pv.index: pv for pv in report.values} if report else {}

        def out(o: Outcome | None) -> BonusOutcomeOut | None:
            return None if o is None else BonusOutcomeOut.from_outcome(o, ids)

        return cls(
            account_id=v.account.id,
            name=v.account.name,
            loan=None
            if v.state is None
            else BonusLoanOut(
                balance=to_cents(v.state.balance),
                current_rate=to_rate(v.state.current_rate),
                current_payment=to_cents(v.state.current_payment),
                next_payment=v.state.first_payment,
                payments_left=v.state.months,
                payoff_date=v.payoff_date,
            ),
            terms=BonusTermsOut.from_terms(config.terms) if config else None,
            products=[
                BonusProductOut(
                    id=ids[i],
                    name=p.name,
                    group=p.group.value,
                    points=p.points,
                    annual_cost=to_cents(p.annual_cost),
                    cost_if_dropped=to_cents(p.cost_if_dropped),
                    always=p.always,
                    selected=p.selected,
                    min_premium=_cents(p.min_premium),
                    account_id=p.account_id,
                    min_balance=_cents(p.min_balance),
                    bundled=p.bundled,
                    renewal_date=p.renewal,
                    premiums=[PremiumIn(year=y, amount=a) for y, a in p.premiums],
                    eligible=v.eligible[i],
                    value=None
                    if i not in values
                    else ProductValueOut(
                        points_added=to_rate(values[i].points_added),
                        value_first_year=to_cents(values[i].value_first_year),
                        value_to_end=to_cents(values[i].value_to_end),
                    ),
                )
                for i, p in enumerate(products)
            ],
            selection=out(report.selection) if report else None,
            everything=out(report.everything) if report else None,
            minimum=out(report.minimum) if report else None,
            cheapest=out(report.cheapest) if report else None,
            suggestions=[
                InsuranceSuggestionOut(
                    name=s.name,
                    last_amount=s.last_amount,
                    last_date=s.last_date,
                    payments=s.payments,
                )
                for s in v.suggestions
            ],
            accounts=[
                AccountChoiceOut(id=a.id, name=a.name, balance=a.balance) for a in v.accounts
            ],
            warnings=list(v.warnings),
        )


class BonusLoanChoiceOut(BaseModel):
    account_id: int
    name: str
    kind: str
    configured: bool
