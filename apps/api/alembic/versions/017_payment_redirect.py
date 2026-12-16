
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "017_payment_redirect"
down_revision = "016_reporting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment_transactions", sa.Column("redirect_url", sa.Text(), nullable=True))
    op.add_column(
        "payment_transactions",
        sa.Column("redirect_method", sa.String(length=10), nullable=False, server_default="GET"),
    )
    op.add_column(
        "payment_transactions",
        sa.Column("redirect_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payment_transactions", "redirect_fields")
    op.drop_column("payment_transactions", "redirect_method")
    op.drop_column("payment_transactions", "redirect_url")
