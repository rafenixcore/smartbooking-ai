"""Allow businesses to reuse a public contact phone number.

Revision ID: a0b1c2d3e4f5
Revises: d9f0a1b2c3d4
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a0b1c2d3e4f5"
down_revision: Union[str, None] = "d9f0a1b2c3d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE businesses "
        "DROP CONSTRAINT IF EXISTS businesses_phone_number_key"
    )
    op.create_index(
        "ix_businesses_phone_number",
        "businesses",
        ["phone_number"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    duplicate = bind.execute(
        sa.text(
            "SELECT 1 FROM businesses "
            "GROUP BY phone_number HAVING count(*) > 1 LIMIT 1"
        )
    ).first()
    if duplicate:
        raise RuntimeError(
            "Cannot restore unique business contact phone while businesses share a number"
        )
    op.drop_index("ix_businesses_phone_number", table_name="businesses")
    op.create_unique_constraint(
        "businesses_phone_number_key", "businesses", ["phone_number"]
    )
