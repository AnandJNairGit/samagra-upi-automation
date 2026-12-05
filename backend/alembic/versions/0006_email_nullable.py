"""Make payment_sessions email column nullable.

Revision ID: 0006_email_nullable
Revises: 0005_reconciliation_batch_id
Create Date: 2026-10-22 10:35:00.000000

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# Revision identifiers, used by Alembic
revision: str = "0006_email_nullable"
down_revision: Union[str, None] = "0005_reconciliation_batch_id"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "payment_sessions",
        "email",
        existing_type=sa.String(320),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "payment_sessions",
        "email",
        existing_type=sa.String(320),
        nullable=False,
    )
