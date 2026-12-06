"""Mortgage rate bonus: the loan's bonus terms and the products that earn it.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bonus_terms",
        sa.Column("account_id", sa.Integer(), primary_key=True),
        sa.Column("base_rate", sa.String(), nullable=False),
        sa.Column("bonus_from", sa.Date(), nullable=False),
        sa.Column("total_cap", sa.String(), nullable=False),
        sa.Column("income_cap", sa.String(), nullable=True),
        sa.Column("insurance_cap", sa.String(), nullable=True),
        sa.Column("investment_cap", sa.String(), nullable=True),
    )
    op.create_table(
        "bonus_products",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "loan_account_id",
            sa.Integer(),
            sa.ForeignKey("bonus_terms.account_id"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("bonus_group", sa.String(), nullable=False),
        sa.Column("points", sa.String(), nullable=False),
        sa.Column("annual_cost", sa.String(), nullable=False),
        sa.Column("cost_if_dropped", sa.String(), nullable=False),
        sa.Column("always", sa.Boolean(), nullable=False),
        sa.Column("selected", sa.Boolean(), nullable=False),
        sa.Column("min_premium", sa.String(), nullable=True),
        sa.Column("account_id", sa.Integer(), nullable=True),
        sa.Column("min_balance", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("bonus_products")
    op.drop_table("bonus_terms")
