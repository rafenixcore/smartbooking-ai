"""Move WhatsApp phone routing to one unique binding per owner.

Legacy business identifiers remain as rollback anchors during the expand phase.
"""

from alembic import op
import sqlalchemy as sa


revision = "ca0300000001"
down_revision = "ca0200000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    missing_owner = bind.execute(sa.text(
        "SELECT id FROM businesses WHERE whatsapp_phone_number_id IS NOT NULL "
        "AND owner_id IS NULL LIMIT 1"
    )).first()
    if missing_owner:
        raise RuntimeError("WhatsApp business binding has no owner; review before migration")
    ambiguous_owner = bind.execute(sa.text(
        "SELECT owner_id FROM businesses WHERE whatsapp_phone_number_id IS NOT NULL "
        "GROUP BY owner_id HAVING count(DISTINCT whatsapp_phone_number_id) > 1 LIMIT 1"
    )).first()
    if ambiguous_owner:
        raise RuntimeError("Owner has multiple WhatsApp phone IDs; review before migration")

    op.create_table(
        "owner_whatsapp_bindings",
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("owners.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("phone_number_id", sa.String(), nullable=False),
        sa.Column("waba_id", sa.String(), nullable=True),
        sa.Column("anchor_business_id", sa.Integer(), sa.ForeignKey("businesses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("phone_number_id", name="uq_owner_whatsapp_bindings_phone_number_id"),
        sa.CheckConstraint("version > 0", name="ck_owner_whatsapp_bindings_version_positive"),
    )
    op.execute(
        "INSERT INTO owner_whatsapp_bindings "
        "(owner_id, phone_number_id, waba_id, anchor_business_id, version) "
        "SELECT owner_id, whatsapp_phone_number_id, waba_id, id, 1 "
        "FROM businesses WHERE whatsapp_phone_number_id IS NOT NULL"
    )


def downgrade() -> None:
    bind = op.get_bind()
    unmirrored = bind.execute(sa.text(
        "SELECT 1 FROM owner_whatsapp_bindings wb "
        "LEFT JOIN businesses b ON b.id = wb.anchor_business_id "
        "WHERE b.id IS NULL OR b.owner_id IS DISTINCT FROM wb.owner_id "
        "OR b.whatsapp_phone_number_id IS DISTINCT FROM wb.phone_number_id "
        "OR b.waba_id IS DISTINCT FROM wb.waba_id LIMIT 1"
    )).first()
    if unmirrored:
        raise RuntimeError("Owner WhatsApp binding is not mirrored by its legacy business anchor")
    op.drop_table("owner_whatsapp_bindings")
