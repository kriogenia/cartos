"""Allocation plans, their steps and cash-account interest terms.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cash_terms",
        sa.Column("account_id", sa.Integer(), primary_key=True),
        sa.Column("rate", sa.String(), nullable=False),
        sa.Column("next_rate", sa.String(), nullable=True),
        sa.Column("next_rate_date", sa.Date(), nullable=True),
        sa.Column("cap", sa.String(), nullable=True),
    )
    op.create_table(
        "allocation_plans",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(), nullable=False),
    )
    op.create_table(
        "allocation_steps",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("plan_id", sa.Integer(), sa.ForeignKey("allocation_plans.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("allocation_steps")
    op.drop_table("allocation_plans")
    op.drop_table("cash_terms")
