from datetime import date
from decimal import Decimal
from typing import Annotated

from sqlmodel import Column, Field, Numeric

ZERO = Decimal("0.00")

DateField = Field(default_factory=date.today)
DecimalField = Field(sa_column=Column(Numeric(10, 2)), decimal_places=2)
DecimalOrNoneField = Field(default=None, sa_column=Column(Numeric(10, 2)), decimal_places=2)
DecimalOrZeroField = Field(default=ZERO, sa_column=Column(Numeric(10, 2)), decimal_places=2)

ADecimal = Annotated[Decimal, Field(sa_column=Column(Numeric(10, 2)), decimal_places=2)]
Percent = Annotated[Decimal, Field(decimal_places=3)]
