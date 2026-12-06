"""Mortgage bonus: premium schedules by policy year and a bundle discount on insurances.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("bonus_terms") as batch:
        batch.add_column(
            sa.Column("bundle_min_policies", sa.Integer(), nullable=False, server_default="2")
        )
    with op.batch_alter_table("bonus_products") as batch:
        batch.add_column(
            sa.Column("bundled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch.add_column(sa.Column("renewal_date", sa.Date(), nullable=True))
    op.create_table(
        "bonus_bundle_tiers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "loan_account_id",
            sa.Integer(),
            sa.ForeignKey("bonus_terms.account_id"),
            nullable=False,
        ),
        sa.Column("from_total", sa.String(), nullable=False),
        sa.Column("discount", sa.String(), nullable=False),
    )
    op.create_table(
        "bonus_premiums",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("bonus_products.id"), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("amount", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("bonus_premiums")
    op.drop_table("bonus_bundle_tiers")
    with op.batch_alter_table("bonus_products") as batch:
        batch.drop_column("renewal_date")
        batch.drop_column("bundled")
    with op.batch_alter_table("bonus_terms") as batch:
        batch.drop_column("bundle_min_policies")
