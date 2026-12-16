from alembic import op

revision = "020_revoke_cross_org_shares"
down_revision = "019_security_compliance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE proposal_shares AS s
           SET revoked_at = now()
          FROM proposals AS p, users AS u
         WHERE s.proposal_id = p.id
           AND s.shared_with_user_id = u.id
           AND s.revoked_at IS NULL
           AND (u.org_id IS NULL OR u.org_id <> p.org_id)
        """
    )


def downgrade() -> None:
    pass
