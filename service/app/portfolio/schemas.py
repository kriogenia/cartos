from decimal import Decimal
from typing import Literal
from datetime import datetime
from dataclasses import dataclass


@dataclass
class CreatePortfolio:
    name: str
    creation_date: datetime
    currency: Literal["EUR"]
    amount: Decimal | None
