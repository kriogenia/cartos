from sqlmodel import Field, SQLModel

from datetime import date


from . import Currency


# class Entry(Base):
#     __tablename__ = "entries"
#
#     id: Mapped[int] = mapped_column(primary_key=True)
#     portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
#     date: Mapped[date] = mapped_column(Date)
#     amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
#
#     __table_args__ = (UniqueConstraint("portfolio_id", "date"),)
#


class Portfolio(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    creation_date: date
    currency: Currency


class Entry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
