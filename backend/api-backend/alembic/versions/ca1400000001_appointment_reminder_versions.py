"""Track reminders per appointment schedule version."""

from alembic import op
import sqlalchemy as sa


revision = "ca1400000001"
down_revision = "ca1300000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "appointments",
        sa.Column("reminder_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "appointments",
        sa.Column("reminder_sent_version", sa.Integer(), nullable=True),
    )
    op.execute(
        "UPDATE appointments SET reminder_sent_version = 1 "
        "WHERE reminder_24h_sent IS TRUE OR reminder_2h_sent IS TRUE"
    )


def downgrade() -> None:
    op.drop_column("appointments", "reminder_sent_version")
    op.drop_column("appointments", "reminder_version")
