"""Store appointment terms and address without inferring legacy agreements."""

from alembic import op
import sqlalchemy as sa


revision = "ca0700000001"
down_revision = "ca0600000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("appointments", sa.Column("service_name_snapshot", sa.String(), nullable=True))
    op.add_column("appointments", sa.Column("duration_minutes_snapshot", sa.Integer(), nullable=True))
    op.add_column("appointments", sa.Column("buffer_minutes_snapshot", sa.Integer(), nullable=True))
    op.add_column("appointments", sa.Column("price_snapshot", sa.Float(), nullable=True))
    op.add_column("appointments", sa.Column("terms_source", sa.String(), server_default="legacy_unknown", nullable=False))
    op.add_column("appointments", sa.Column("location_address_snapshot", sa.Text(), nullable=True))
    op.add_column("appointments", sa.Column("location_source", sa.String(), server_default="legacy_unknown", nullable=False))
    op.add_column("appointments", sa.Column("operational_interval_confirmed", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column("appointments", "operational_interval_confirmed")
    op.drop_column("appointments", "location_source")
    op.drop_column("appointments", "location_address_snapshot")
    op.drop_column("appointments", "terms_source")
    op.drop_column("appointments", "price_snapshot")
    op.drop_column("appointments", "buffer_minutes_snapshot")
    op.drop_column("appointments", "duration_minutes_snapshot")
    op.drop_column("appointments", "service_name_snapshot")
