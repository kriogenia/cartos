"""App-owned tables (never the Bluecoins backup, ADR-0001/0002)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, String, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class DecimalText(TypeDecorator[Decimal]):
    """Exact decimals stored as text (SQLite has no decimal type; floats would lose digits)."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value: Decimal | None, dialect: object) -> str | None:
        return None if value is None else str(value)

    def process_result_value(self, value: str | None, dialect: object) -> Decimal | None:
        return None if value is None else Decimal(value)


class Base(DeclarativeBase):
    pass


class AccountPlanRow(Base):
    __tablename__ = "account_plans"

    account_id: Mapped[int] = mapped_column(primary_key=True)
    annual_return: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    monthly_contribution: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    target_value: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class SettingRow(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(String)


class LoanTermsRow(Base):
    __tablename__ = "loan_terms"

    account_id: Mapped[int] = mapped_column(primary_key=True)
    annual_rate: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    monthly_payment: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    unbonified_rate: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    insurance_monthly: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    maturity_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class CashTermsRow(Base):
    __tablename__ = "cash_terms"

    account_id: Mapped[int] = mapped_column(primary_key=True)
    rate: Mapped[Decimal] = mapped_column(DecimalText)
    next_rate: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    next_rate_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    cap: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    tax_rate: Mapped[Decimal] = mapped_column(DecimalText, default=Decimal(0))


class AllocationPlanRow(Base):
    __tablename__ = "allocation_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String)


class AllocationStepRow(Base):
    __tablename__ = "allocation_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("allocation_plans.id"))
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String)
    account_id: Mapped[int] = mapped_column(Integer)
    amount: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    bonus: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    source_account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    backup_account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
