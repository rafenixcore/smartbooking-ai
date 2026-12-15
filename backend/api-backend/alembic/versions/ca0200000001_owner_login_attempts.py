"""Persist failed owner login attempts."""

from alembic import op
import sqlalchemy as sa


revision = "ca0200000001"
down_revision = "ca0100000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "owner_login_attempts",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("email_hash", sa.String(length=64), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index(
        "ix_owner_login_attempts_email_time",
        "owner_login_attempts",
        ["email_hash", "created_at"],
    )
    op.create_index(
        "ix_owner_login_attempts_ip_time",
        "owner_login_attempts",
        ["ip_hash", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_owner_login_attempts_ip_time", table_name="owner_login_attempts")
    op.drop_index("ix_owner_login_attempts_email_time", table_name="owner_login_attempts")
    op.drop_table("owner_login_attempts")
