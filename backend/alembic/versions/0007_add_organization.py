"""Add organization column to payment_sessions table.

Revision ID: 0007_add_organization
Revises: 0006_email_nullable
Create Date: 2026-12-07 17:35:00.000000

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# Revision identifiers, used by Alembic
revision: str = "0007_add_organization"
down_revision: Union[str, None] = "0006_email_nullable"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payment_sessions",
        sa.Column("organization", sa.String(length=200), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payment_sessions", "organization")
