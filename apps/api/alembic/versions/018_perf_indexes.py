
from __future__ import annotations

from alembic import op

revision = "018_perf_indexes"
down_revision = "017_payment_redirect"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_proposals_org_active", "proposals", ["org_id", "is_deleted"])
    op.create_index("ix_proposals_created_at", "proposals", ["created_at"])
    op.create_index(
        "ix_proposals_status_active", "proposals", ["status"],
        postgresql_where="is_deleted = false",
    )
    op.create_index("ix_proposals_created_by", "proposals", ["created_by"])

    op.create_index("ix_users_org_active", "users", ["org_id", "is_active"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_created_at", "users", ["created_at"])


def downgrade() -> None:
    for name, table in (
        ("ix_users_created_at", "users"),
        ("ix_users_role", "users"),
        ("ix_users_org_active", "users"),
        ("ix_proposals_created_by", "proposals"),
        ("ix_proposals_status_active", "proposals"),
        ("ix_proposals_created_at", "proposals"),
        ("ix_proposals_org_active", "proposals"),
    ):
        op.drop_index(name, table_name=table)
