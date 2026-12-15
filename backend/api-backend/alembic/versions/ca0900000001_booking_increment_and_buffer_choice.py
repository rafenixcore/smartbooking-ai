"""Configure offered start increments and record explicit service buffers."""

from alembic import op
import sqlalchemy as sa


revision = "ca0900000001"
down_revision = "ca0800000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("appointment_start_increment_minutes", sa.Integer(), server_default="15", nullable=False),
    )
    op.create_check_constraint(
        "ck_business_appointment_start_increment",
        "businesses",
        "appointment_start_increment_minutes >= 1",
    )
    op.add_column(
        "services",
        sa.Column("buffer_configured", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("services", "buffer_configured")
    op.drop_constraint("ck_business_appointment_start_increment", "businesses", type_="check")
    op.drop_column("businesses", "appointment_start_increment_minutes")
