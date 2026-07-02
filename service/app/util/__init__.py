from datetime import date
from decimal import Decimal

from sqlmodel import Column, Field, Numeric

DateField = Field(default_factory=date.today)
DecimalField = Field(sa_column=Column(Numeric(10, 2)), decimal_places=2)
DecimalOrNoneField = Field(default=None, sa_column=Column(Numeric(10, 2)), decimal_places=2)
DecimalOrZeroField = Field(default=Decimal("0.00"), sa_column=Column(Numeric(10, 2)), decimal_places=2)
