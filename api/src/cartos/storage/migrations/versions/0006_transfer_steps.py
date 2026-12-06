"""Transfer steps: where the money comes from, and when it moves.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("allocation_steps", sa.Column("source_account_id", sa.Integer(), nullable=True))
    op.add_column("allocation_steps", sa.Column("start_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("allocation_steps", "start_date")
    op.drop_column("allocation_steps", "source_account_id")
