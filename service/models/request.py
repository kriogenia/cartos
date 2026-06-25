from typing import Literal
from datetime import datetime
from dataclasses import dataclass


@dataclass
class Portfolio:
    name: str
    creation_date: datetime
    currency: Literal["EUR"]
