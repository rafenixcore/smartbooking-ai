"""Add reversible customer archival."""

from alembic import op
import sqlalchemy as sa


revision = "ca0100000001"
down_revision = "a0b1c2d3e4f5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("customers", "is_active")
