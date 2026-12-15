"""Persist explicit appointment decisions made when applying a closure."""

from alembic import op
import sqlalchemy as sa


revision = "ca0800000001"
down_revision = "ca0700000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("schedule_exceptions", sa.Column("resolution_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("schedule_exceptions", "resolution_json")
