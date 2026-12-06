"""Loan terms entered by the user.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "loan_terms",
        sa.Column("account_id", sa.Integer(), primary_key=True),
        sa.Column("annual_rate", sa.String(), nullable=True),
        sa.Column("monthly_payment", sa.String(), nullable=True),
        sa.Column("unbonified_rate", sa.String(), nullable=True),
        sa.Column("insurance_monthly", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("loan_terms")
