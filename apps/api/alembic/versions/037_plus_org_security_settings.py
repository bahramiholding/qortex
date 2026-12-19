"""v8.3.10 — تنظیمات امنیتی هر سازمان (app/models/org_security.py) زیر RLS سازمانی

  • ۲FA اجباری برای مدیرانِ همان سازمان (پیش‌فرض خاموش)
  • اجازهٔ فرستادن طرح به هوش مصنوعی بیرونی (پیش‌فرض روشن — همان رفتار پیشین)

خواندن برای همه آزاد است (فقط دو کلید بله/نه، بی دادهٔ حساس) تا هر کس طرح سازمانی را می‌بیند — حتی ناظر یا
سازمان والد — همان تصمیم «هوش مصنوعی بیرونی» آن سازمان را بگیرد؛ نوشتن فقط برای اعضای همان سازمان (و در کد، فقط
مدیر سازمان یا مدیر پلتفرم: routers/user_management.py).

نبودِ ردیف = پیش‌فرض‌ها؛ پس این مهاجرت داده‌ای نمی‌سازد و هیچ رفتاری را برای سازمان‌های فعلی عوض نمی‌کند.
جدول تازه است و به هیچ جدول دیگری (از جمله لایسنس و سازمان‌ها) دست نمی‌زند. هر دستور در یک op.execute جدا (asyncpg).
"""
from alembic import op

revision = "037_plus_org_security_settings"
down_revision = "036_plus_rls_tickets_config"
branch_labels = None
depends_on = None

TABLE = "org_security_settings"

CREATE = """
CREATE TABLE IF NOT EXISTS org_security_settings (
    org_id UUID PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
    require_admin_2fa BOOLEAN NOT NULL DEFAULT false,
    external_ai_allowed BOOLEAN NOT NULL DEFAULT true,
    updated_by UUID REFERENCES users(id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def upgrade() -> None:
    op.execute(CREATE)
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    for name in ("qx_read", "qx_insert", "qx_update", "qx_delete"):
        op.execute(f"DROP POLICY IF EXISTS {name} ON {TABLE}")
    op.execute(f"CREATE POLICY qx_read ON {TABLE} FOR SELECT USING (true)")
    op.execute(f"CREATE POLICY qx_insert ON {TABLE} FOR INSERT WITH CHECK (qx_org_member(org_id))")
    op.execute(f"CREATE POLICY qx_update ON {TABLE} FOR UPDATE USING (qx_org_member(org_id)) WITH CHECK (qx_org_member(org_id))")
    op.execute(f"CREATE POLICY qx_delete ON {TABLE} FOR DELETE USING (qx_org_member(org_id))")


def downgrade() -> None:
    op.execute(f"DROP TABLE IF EXISTS {TABLE}")
