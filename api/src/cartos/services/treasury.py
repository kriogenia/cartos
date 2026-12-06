"""Treasury use case."""

from __future__ import annotations

from collections.abc import Collection
from datetime import date

from cartos.domain.classification import Classifier
from cartos.domain.funds import reference_date
from cartos.domain.ledger import Ledger
from cartos.domain.treasury import Treasury, build_treasury


def get_treasury(
    ledger: Ledger, classifier: Classifier, treasury_accounts: Collection[str]
) -> Treasury:
    """Positions, accrued value, ladder and upcoming events as of the latest real transaction."""
    ids = {a.id for a in ledger.accounts if a.name in treasury_accounts}
    return build_treasury(ledger, ids, classifier, reference_date(ledger) or date.today())
