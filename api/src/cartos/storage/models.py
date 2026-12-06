"""App-owned tables (never the Bluecoins backup, ADR-0001/0002)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, TypeDecorator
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
    note: Mapped[str | None] = mapped_column(String, nullable=True)


class BonusTermsRow(Base):
    __tablename__ = "bonus_terms"

    account_id: Mapped[int] = mapped_column(primary_key=True)
    base_rate: Mapped[Decimal] = mapped_column(DecimalText)
    bonus_from: Mapped[date] = mapped_column(Date)
    total_cap: Mapped[Decimal] = mapped_column(DecimalText)
    income_cap: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    insurance_cap: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    investment_cap: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    bundle_min_policies: Mapped[int] = mapped_column(Integer, default=2)


class BonusProductRow(Base):
    __tablename__ = "bonus_products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    loan_account_id: Mapped[int] = mapped_column(ForeignKey("bonus_terms.account_id"))
    position: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String)
    bonus_group: Mapped[str] = mapped_column(String)
    points: Mapped[Decimal] = mapped_column(DecimalText)
    annual_cost: Mapped[Decimal] = mapped_column(DecimalText)
    cost_if_dropped: Mapped[Decimal] = mapped_column(DecimalText)
    always: Mapped[bool] = mapped_column(Boolean)
    selected: Mapped[bool] = mapped_column(Boolean)
    min_premium: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_balance: Mapped[Decimal | None] = mapped_column(DecimalText, nullable=True)
    bundled: Mapped[bool] = mapped_column(Boolean, default=False)
    renewal_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class BonusBundleTierRow(Base):
    __tablename__ = "bonus_bundle_tiers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    loan_account_id: Mapped[int] = mapped_column(ForeignKey("bonus_terms.account_id"))
    from_total: Mapped[Decimal] = mapped_column(DecimalText)
    discount: Mapped[Decimal] = mapped_column(DecimalText)


class BonusPremiumRow(Base):
    __tablename__ = "bonus_premiums"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("bonus_products.id"))
    year: Mapped[int] = mapped_column(Integer)
    amount: Mapped[Decimal] = mapped_column(DecimalText)
