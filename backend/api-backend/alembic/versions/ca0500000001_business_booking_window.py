"""Add optional business-level booking notice and horizon settings."""

from alembic import op
import sqlalchemy as sa


revision = "ca0500000001"
down_revision = "ca0400000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "businesses",
        sa.Column("min_booking_notice_minutes", sa.Integer(), nullable=True),
    )
    op.add_column(
        "businesses",
        sa.Column("max_booking_advance_days", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "ck_business_min_booking_notice_nonnegative",
        "businesses",
        "min_booking_notice_minutes IS NULL OR min_booking_notice_minutes >= 0",
    )
    op.create_check_constraint(
        "ck_business_max_booking_advance_positive",
        "businesses",
        "max_booking_advance_days IS NULL OR max_booking_advance_days > 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_business_max_booking_advance_positive", "businesses", type_="check")
    op.drop_constraint("ck_business_min_booking_notice_nonnegative", "businesses", type_="check")
    op.drop_column("businesses", "max_booking_advance_days")
    op.drop_column("businesses", "min_booking_notice_minutes")
