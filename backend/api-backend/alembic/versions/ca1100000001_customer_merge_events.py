"""Audit guided customer merges and preserve transferred references."""

from alembic import op
import sqlalchemy as sa


revision = "ca1100000001"
down_revision = "ca1000000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_customers_business_phone_normalized "
        "ON customers (business_id, (CASE WHEN phone_number LIKE 'tg:%' "
        "THEN phone_number ELSE regexp_replace(phone_number, '[^0-9]', '', 'g') END))"
    )
    op.create_table(
        "customer_merge_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("business_id", sa.Integer(), sa.ForeignKey("businesses.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("primary_customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("primary_name_before", sa.String(), nullable=True),
        sa.Column("primary_name_after", sa.String(), nullable=True),
        sa.Column("source_name_snapshot", sa.String(), nullable=True),
        sa.Column("source_phone_snapshot", sa.String(), nullable=False),
        sa.Column("moved_appointment_ids", sa.JSON(), nullable=False),
        sa.Column("moved_waitlist_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "source_customer_id <> primary_customer_id",
            name="ck_customer_merge_distinct_records",
        ),
    )
    op.create_index(
        "ix_customer_merge_events_business_created",
        "customer_merge_events",
        ["business_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_customer_merge_events_business_created", table_name="customer_merge_events")
    op.drop_table("customer_merge_events")
    op.execute("DROP INDEX ix_customers_business_phone_normalized")
