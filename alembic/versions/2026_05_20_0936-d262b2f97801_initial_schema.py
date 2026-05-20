"""initial schema

Revision ID: d262b2f97801
Revises:
Create Date: 2026-05-20 09:36:16.678148

"""

from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op

from pgivm.definition import IMMVDefinition

# revision identifiers, used by Alembic.
revision: str = "d262b2f97801"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "tablea",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("field_a", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("field_b", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "tableb",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("remote_id", sa.Integer(), nullable=False),
        sa.Column("filter_a", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["remote_id"], ["tablea.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_immv(
        IMMVDefinition(
            "table_ivm",
            "SELECT tablea.id, tablea.field_a "
            "FROM tablea JOIN tableb ON tablea.id = tableb.remote_id "
            "WHERE tableb.filter_a IS true",
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_immv(
        IMMVDefinition(
            "table_ivm",
            "SELECT tablea.id, tablea.field_a "
            "FROM tablea JOIN tableb ON tablea.id = tableb.remote_id "
            "WHERE tableb.filter_a IS true",
        )
    )
    op.drop_table("tableb")
    op.drop_table("tablea")
