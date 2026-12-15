"""Add active owner-calendar intervals and release cancelled appointment slots.

Existing appointments are preserved unchanged.  Their operational intervals
must be reviewed before backfilling occupancies; the application checks them
under the owner lock in the meantime.  Downgrade can restore the former unique
constraint only if no retained cancellations share a service and instant.
"""

from alembic import op
import sqlalchemy as sa


revision = "ca0400000001"
down_revision = "ca0300000002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "appointment_occupancies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("appointment_id", sa.Integer(), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id", ondelete="CASCADE"), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("appointment_id", name="uq_appointment_occupancy_appointment"),
        sa.CheckConstraint("start_at < end_at", name="ck_appointment_occupancy_positive_interval"),
    )
    op.create_index(
        "ix_appointment_occupancies_owner_start",
        "appointment_occupancies",
        ["owner_id", "start_at"],
    )
    op.execute(
        "ALTER TABLE appointment_occupancies "
        "ADD CONSTRAINT ex_appointment_occupancies_owner_interval "
        "EXCLUDE USING gist (owner_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&)"
    )
    op.drop_constraint("uq_appointment_service_datetime", "appointments", type_="unique")


def downgrade() -> None:
    duplicates = op.get_bind().execute(sa.text(
        "SELECT 1 FROM appointments GROUP BY service_id, date HAVING count(*) > 1 LIMIT 1"
    )).first()
    if duplicates:
        raise RuntimeError(
            "Cannot restore legacy service/date uniqueness while retained appointments share a slot"
        )
    op.create_unique_constraint(
        "uq_appointment_service_datetime", "appointments", ["service_id", "date"]
    )
    op.drop_index("ix_appointment_occupancies_owner_start", table_name="appointment_occupancies")
    op.drop_table("appointment_occupancies")
