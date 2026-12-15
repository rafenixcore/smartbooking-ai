"""Add the owner's shared travel margin between business locations."""

from alembic import op
import sqlalchemy as sa


revision = "ca0600000001"
down_revision = "ca0500000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("owners", sa.Column("travel_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_owner_travel_minutes_nonnegative",
        "owners",
        "travel_minutes IS NULL OR travel_minutes >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_owner_travel_minutes_nonnegative", "owners", type_="check")
    op.drop_column("owners", "travel_minutes")
