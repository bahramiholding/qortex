"""ایندکس ستون‌های پرکاربرد بی‌ایندکس — v8.3.8 (ممیزی: QX-PERF-03)

در ممیزی، ۸۴ ستون کلید خارجی بدون ایندکس پیدا شد. بیشترشان ستون‌های «چه کسی ساخت/تأیید کرد» هستند که
در جست‌وجو به کار نمی‌روند. این‌ها در مسیرهای پرتکرار خوانده می‌شوند و بدون ایندکس، هر خواندن کل جدول را
می‌پیمود (مثلاً پیوست‌های هر پیام تیکت، نظرهای هر طرح، فهرست‌های هر سازمان زیر RLS).

فقط ایندکس ساخته می‌شود؛ هیچ داده یا ستونی تغییر نمی‌کند. ستونی که در این پایگاه نیست رد می‌شود
(IF NOT EXISTS و بررسی information_schema)، پس روی هر پایگاهِ 033 بی‌خطر است.
"""
from alembic import op

revision = "034_plus_fk_indexes"
down_revision = "033_plus_phone_verified"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_proposal_comments_proposal_id", "proposal_comments", "proposal_id"),
    ("ix_proposal_versions_proposal_id", "proposal_versions", "proposal_id"),
    ("ix_proposal_shares_shared_with_user_id", "proposal_shares", "shared_with_user_id"),
    ("ix_proposal_observers_org_id", "proposal_observers", "org_id"),
    ("ix_workflow_instances_org_id", "workflow_instances", "org_id"),
    ("ix_workflow_actions_instance_id", "workflow_actions", "instance_id"),
    ("ix_ticket_attachments_message_id", "ticket_attachments", "message_id"),
    ("ix_ticket_participants_user_id", "ticket_participants", "user_id"),
    ("ix_tickets_category_id", "tickets", "category_id"),
    ("ix_organization_memberships_department_id", "organization_memberships", "department_id"),
    ("ix_user_role_assignments_org_id", "user_role_assignments", "org_id"),
    ("ix_user_org_tags_user_id", "user_org_tags", "user_id"),
    ("ix_api_keys_org_id", "api_keys", "org_id"),
    ("ix_alerts_org_id", "alerts", "org_id"),
    ("ix_saved_filters_org_id", "saved_filters", "org_id"),
    ("ix_trash_purge_requests_org_id", "trash_purge_requests", "org_id"),
    ("ix_trash_purge_requests_proposal_id", "trash_purge_requests", "proposal_id"),
    ("ix_data_erasure_requests_org_id", "data_erasure_requests", "org_id"),
)


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    return bool(bind.exec_driver_sql(
        "SELECT 1 FROM information_schema.columns WHERE table_schema='public' "
        f"AND table_name='{table}' AND column_name='{column}'"
    ).scalar())


def upgrade() -> None:
    for name, table, column in INDEXES:
        if _has_column(table, column):
            op.execute(f'CREATE INDEX IF NOT EXISTS {name} ON {table} ("{column}")')


def downgrade() -> None:
    for name, _table, _column in INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {name}")
