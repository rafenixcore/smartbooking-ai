"""Recoverable inbound event and outbound intent for WhatsApp."""

from alembic import op
import sqlalchemy as sa


revision = "ca1000000001"
down_revision = "ca0900000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inbound_channel_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("provider_event_id", sa.String(length=255), nullable=False),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("business_id", sa.Integer(), sa.ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("phone_number_id", sa.String(length=255), nullable=False),
        sa.Column("sender_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="processing", nullable=False),
        sa.Column("send_status", sa.String(length=16), server_default="none", nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="1", nullable=False),
        sa.Column("effect_kind", sa.String(length=32), nullable=True),
        sa.Column("effect_result", sa.JSON(), nullable=True),
        sa.Column("reply_payload", sa.JSON(), nullable=True),
        sa.Column("context_snapshot", sa.JSON(), nullable=True),
        sa.Column("provider_response_id", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("channel", "provider_event_id", name="uq_inbound_channel_event_provider"),
        sa.CheckConstraint(
            "status IN ('processing', 'retryable', 'completed', 'delivery_unknown')",
            name="ck_inbound_channel_event_status",
        ),
        sa.CheckConstraint(
            "send_status IN ('none', 'prepared', 'sending', 'sent', 'unknown')",
            name="ck_inbound_channel_event_send_status",
        ),
    )
    op.create_index("ix_inbound_channel_events_status_lease", "inbound_channel_events", ["status", "lease_until"])
    op.create_index("ix_inbound_channel_events_owner", "inbound_channel_events", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_inbound_channel_events_owner", table_name="inbound_channel_events")
    op.drop_index("ix_inbound_channel_events_status_lease", table_name="inbound_channel_events")
    op.drop_table("inbound_channel_events")
