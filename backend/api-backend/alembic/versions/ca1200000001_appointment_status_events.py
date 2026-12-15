"""Keep an owner-attributed history of appointment status changes."""

from alembic import op
import sqlalchemy as sa


revision = "ca1200000001"
down_revision = "ca1100000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Convert the exact legacy labels already recognized by the application.
    # Any other value is intentionally left untouched so the closed-state
    # constraint fails visibly and requires explicit review rather than guessing.
    op.execute("""
        UPDATE appointments
        SET status = CASE lower(status)
            WHEN 'pending' THEN 'P'
            WHEN 'confirmed' THEN 'C'
            WHEN 'cancelled' THEN 'A'
            WHEN 'canceled' THEN 'A'
            WHEN 'completed' THEN 'D'
            ELSE status
        END
        WHERE status IS NOT NULL
    """)
    op.alter_column("appointments", "status", existing_type=sa.String(), type_=sa.String(length=1), nullable=False)
    op.create_check_constraint(
        "ck_appointments_status_closed",
        "appointments",
        "status IN ('P', 'C', 'A', 'D')",
    )
    op.create_table(
        "appointment_status_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("appointment_id", sa.Integer(), nullable=False),
        sa.Column("business_id", sa.Integer(), sa.ForeignKey("businesses.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("previous_status", sa.String(length=1), nullable=False),
        sa.Column("next_status", sa.String(length=1), nullable=False),
        sa.Column("actor_source", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("previous_status IN ('P', 'C', 'A', 'D')", name="ck_appointment_status_events_previous"),
        sa.CheckConstraint("next_status IN ('P', 'C', 'A', 'D')", name="ck_appointment_status_events_next"),
    )
    op.create_index("ix_appointment_status_events_appointment_id", "appointment_status_events", ["appointment_id"])
    op.create_index("ix_appointment_status_events_business_created", "appointment_status_events", ["business_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_appointment_status_events_business_created", table_name="appointment_status_events")
    op.drop_index("ix_appointment_status_events_appointment_id", table_name="appointment_status_events")
    op.drop_table("appointment_status_events")
    op.execute("ALTER TABLE appointments DROP CONSTRAINT IF EXISTS ck_appointments_status_closed")
    op.execute("ALTER TABLE appointments ALTER COLUMN status DROP NOT NULL")
    op.execute("ALTER TABLE appointments ALTER COLUMN status TYPE VARCHAR")
