"""Tax rate on cash interest and a bonus on fixed allocation steps.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cash_terms", sa.Column("tax_rate", sa.String(), nullable=False, server_default="0")
    )
    op.add_column("allocation_steps", sa.Column("bonus", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("allocation_steps", "bonus")
    op.drop_column("cash_terms", "tax_rate")
