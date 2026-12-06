"""Maturity date of a loan.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("loan_terms", sa.Column("maturity_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("loan_terms", "maturity_date")
