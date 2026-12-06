from __future__ import annotations

from datetime import date, datetime, time

from cartos.domain.funds import reference_date
from cartos.domain.history import NetWorthPoint, net_worth_history
from cartos.domain.ledger import AccountKind, Ledger
from cartos.domain.overview import Overview, build_overview


def get_overview(ledger: Ledger, as_of: date | None = None) -> Overview:
    """Overview as of the end of ``as_of`` (a day), or of all real rows when omitted."""
    end_of_day: datetime | None = datetime.combine(as_of, time.max) if as_of else None
    return build_overview(ledger, as_of=end_of_day)


HOUSING_KINDS = (AccountKind.PROPERTY, AccountKind.MORTGAGE)


def get_net_worth_history(ledger: Ledger, *, include_housing: bool = True) -> list[NetWorthPoint]:
    """Month-end net worth up to the latest real transaction.

    Without housing the property and its mortgage are left out, which shows the trend of the
    financial net worth instead of the step when they were added.
    """
    today = reference_date(ledger)
    if today is None:
        return []
    return net_worth_history(ledger, today, exclude_kinds=() if include_housing else HOUSING_KINDS)
