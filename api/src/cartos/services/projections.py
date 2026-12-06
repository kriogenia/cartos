"""Projection use case: funds, plans and settings in; scenarios, targets and ranges out."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from cartos.domain.classification import Classifier
from cartos.domain.funds import FundSummary, monthly_series, reference_date
from cartos.domain.ledger import Ledger
from cartos.domain.plans import AccountPlan, ProjectionSettings
from cartos.domain.projections import (
    Band,
    ProjectionPoint,
    YearRow,
    after_tax_value,
    bootstrap,
    deflate,
    months_to_target,
    required_contribution,
    scenarios,
    scheduled_contributions,
    yearly_rows,
)
from cartos.services.funds import fund_summaries

MIN_BOOTSTRAP_MONTHS = 12
"""Funds with less history get no Monte Carlo range."""
ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class PointView:
    """A projected month with the value in the four ways the page can show it."""

    date: date
    months: int
    contribution: Decimal
    invested: Decimal
    value: Decimal
    real_value: Decimal
    """In today's money."""
    after_tax_value: Decimal
    real_after_tax_value: Decimal


@dataclass(frozen=True, slots=True)
class ScenarioView:
    name: str
    annual_return: Decimal | None
    """``None`` for the total, which mixes several returns."""
    points: tuple[PointView, ...]


@dataclass(frozen=True, slots=True)
class TargetAnalysis:
    target_value: Decimal
    target_date: date | None
    months_to_target: Mapping[str, int | None]
    """Per scenario: months until the target is reached within the horizon (``None`` = never)."""
    required_monthly: Decimal | None
    """Flat monthly contribution to hit the target by the date at the base return."""


@dataclass(frozen=True, slots=True)
class FundProjection:
    summary: FundSummary
    plan: AccountPlan | None
    annual_return: Decimal
    return_is_default: bool
    contribution_source: str
    """``plan`` (a flat amount the user set) or ``schedule`` (Bluecoins scheduled transfers)."""
    scenarios: tuple[ScenarioView, ...]
    yearly: tuple[YearRow, ...]
    """Calendar-year roll-forward of the base scenario."""
    target: TargetAnalysis | None
    bands: tuple[Band, ...] | None
    """Monte Carlo p10/p50/p90 from the fund's own monthly returns (needs 12+ months)."""


@dataclass(frozen=True, slots=True)
class ProjectionReport:
    as_of: date | None
    horizon_years: int
    settings: ProjectionSettings
    funds: tuple[FundProjection, ...]
    total: tuple[ScenarioView, ...]
    """The funds added together, scenario by scenario."""


def _views(
    points: tuple[ProjectionPoint, ...], settings: ProjectionSettings
) -> tuple[PointView, ...]:
    return tuple(
        PointView(
            date=p.date,
            months=p.months,
            contribution=p.contribution,
            invested=p.invested,
            value=p.value,
            real_value=deflate(p.value, p.months, settings.inflation),
            after_tax_value=(taxed := after_tax_value(p.value, p.invested, settings.tax_rate)),
            real_after_tax_value=deflate(taxed, p.months, settings.inflation),
        )
        for p in points
    )


def _months_until(today: date, target: date) -> int:
    return (target.year - today.year) * 12 + target.month - today.month


def build_projections(
    ledger: Ledger,
    classifier: Classifier,
    treasury_accounts: Collection[str],
    plans: Mapping[int, AccountPlan],
    settings: ProjectionSettings,
    horizon_years: int,
) -> ProjectionReport:
    today = reference_date(ledger)
    if today is None:
        return ProjectionReport(None, horizon_years, settings, (), ())
    months = horizon_years * 12
    funds: list[FundProjection] = []
    for summary in fund_summaries(ledger, classifier, treasury_accounts):
        plan = plans.get(summary.account.id)
        annual = plan.annual_return if plan and plan.annual_return is not None else None
        rate = annual if annual is not None else settings.default_annual_return
        flat = plan.monthly_contribution if plan else None
        contributions = (
            [flat] * months
            if flat is not None
            else scheduled_contributions(ledger, summary.account.id, today, months)
        )
        raw = scenarios(
            start=today,
            start_value=summary.value,
            start_invested=summary.contributions,
            base_return=rate,
            spread=settings.scenario_spread,
            contributions=contributions,
        )
        base = next(s for s in raw if s.name == "base")

        target = None
        if plan and plan.target_value is not None:
            needed = None
            if plan.target_date is not None:
                needed = required_contribution(
                    start_value=summary.value,
                    target=plan.target_value,
                    annual_return=rate,
                    months=_months_until(today, plan.target_date),
                )
            target = TargetAnalysis(
                target_value=plan.target_value,
                target_date=plan.target_date,
                months_to_target={
                    s.name: months_to_target(s.points, plan.target_value) for s in raw
                },
                required_monthly=needed,
            )

        bands = None
        if summary.months >= MIN_BOOTSTRAP_MONTHS:
            history = [
                r.period_return
                for r in monthly_series(ledger, summary.account.id, classifier, as_of=today)
                if r.period_return is not None
            ]
            bands = bootstrap(
                start_value=summary.value, contributions=contributions, monthly_returns=history
            )

        funds.append(
            FundProjection(
                summary=summary,
                plan=plan,
                annual_return=rate,
                return_is_default=annual is None,
                contribution_source="plan" if flat is not None else "schedule",
                scenarios=tuple(
                    ScenarioView(s.name, s.annual_return, _views(s.points, settings)) for s in raw
                ),
                yearly=yearly_rows(base.points),
                target=target,
                bands=bands,
            )
        )
    return ProjectionReport(today, horizon_years, settings, tuple(funds), _total(funds))


def _total(funds: list[FundProjection]) -> tuple[ScenarioView, ...]:
    if not funds:
        return ()
    totals: list[ScenarioView] = []
    for index, template in enumerate(funds[0].scenarios):
        points = tuple(
            PointView(
                date=first.date,
                months=first.months,
                contribution=sum((f.scenarios[index].points[i].contribution for f in funds), ZERO),
                invested=sum((f.scenarios[index].points[i].invested for f in funds), ZERO),
                value=sum((f.scenarios[index].points[i].value for f in funds), ZERO),
                real_value=sum((f.scenarios[index].points[i].real_value for f in funds), ZERO),
                after_tax_value=sum(
                    (f.scenarios[index].points[i].after_tax_value for f in funds), ZERO
                ),
                real_after_tax_value=sum(
                    (f.scenarios[index].points[i].real_after_tax_value for f in funds), ZERO
                ),
            )
            for i, first in enumerate(template.points)
        )
        totals.append(ScenarioView(template.name, None, points))
    return tuple(totals)
