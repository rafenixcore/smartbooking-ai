"""Persist a WhatsApp sender's active business choice per owner and binding version."""

from alembic import op
import sqlalchemy as sa


revision = "ca0300000002"
down_revision = "ca0300000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "owner_whatsapp_conversation_states",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone_number", sa.String(), nullable=False),
        sa.Column(
            "selected_business_id",
            sa.Integer(),
            sa.ForeignKey("businesses.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("binding_version", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "owner_id", "phone_number", name="uq_owner_whatsapp_conversation_sender"
        ),
    )
    op.create_index(
        "ix_owner_whatsapp_conversation_states_owner_id",
        "owner_whatsapp_conversation_states",
        ["owner_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_owner_whatsapp_conversation_states_owner_id",
        table_name="owner_whatsapp_conversation_states",
    )
    op.drop_table("owner_whatsapp_conversation_states")
