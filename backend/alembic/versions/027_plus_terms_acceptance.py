"""پذیرش «قوانین و مقررات» روی سرور (app/models/user_management.py › TermsAcceptance).

v8.2 — رفع «relation "terms_acceptances" already exists»:
مهاجرت 013_tenancy از قبل جدولی با همین نام ولی با طرح قدیمی ساخته بود
(terms_id از نوع uuid و کلید خارجی به terms_versions، ستون source_ip، بدون version/via).
پس روی پایگاه دادهٔ تازه، این مهاجرت با DuplicateTable می‌افتاد و — چون همهٔ مهاجرت‌ها در یک
تراکنش‌اند — کل upgrade برمی‌گشت و api بالا نمی‌آمد.

حالا:
  • اگر جدول قدیمی ۰۱۳ هست ← با نام terms_acceptances_legacy_013 نگه داشته می‌شود (داده از دست نمی‌رود)،
    جدول تازه ساخته می‌شود و پذیرش‌های قدیمی (با نسخه از terms_versions) به آن منتقل می‌شوند؛
  • اگر جدول از قبل طرح تازه را دارد (مثلاً create_all در محیط توسعه) ← دست نمی‌خورد؛
  • در غیر این صورت ← مثل قبل ساخته می‌شود.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "027_plus_terms_acceptance"
down_revision = "026_plus_totp_encrypt"
branch_labels = None
depends_on = None

TABLE = "terms_acceptances"
LEGACY = "terms_acceptances_legacy_013"
LEGACY_FK_COLUMNS = ("user_id", "terms_id")   # کلیدهای خارجی جدول ۰۱۳ (نام پیش‌فرض PostgreSQL: <جدول>_<ستون>_fkey)


def _columns(table: str) -> set[str]:
    bind = op.get_bind()
    rows = bind.exec_driver_sql(
        "SELECT column_name FROM information_schema.columns "
        f"WHERE table_schema = current_schema() AND table_name = '{table}'"
    ).fetchall()
    return {r[0] for r in rows}


def _rename_legacy_objects(table: str, old_prefix: str, new_prefix: str) -> None:
    """کلید اصلی و کلیدهای خارجی جدول قدیمی هم هم‌نام جدول شوند تا جدول تازه دقیقاً همان نام‌های
    پیش‌فرض (terms_acceptances_pkey، terms_acceptances_user_id_fkey) را بگیرد — نه ..._fkey1."""
    op.execute(f"ALTER INDEX IF EXISTS {old_prefix}_pkey RENAME TO {new_prefix}_pkey")
    for col in LEGACY_FK_COLUMNS:
        old, new = f"{old_prefix}_{col}_fkey", f"{new_prefix}_{col}_fkey"
        op.execute(f"""
            DO $$ BEGIN
              IF EXISTS (SELECT 1 FROM pg_constraint
                          WHERE conrelid = '{table}'::regclass AND conname = '{old}') THEN
                ALTER TABLE {table} RENAME CONSTRAINT {old} TO {new};
              END IF;
            END $$""")


def upgrade() -> None:
    existing = _columns(TABLE)
    if existing and {"version", "via"} <= existing:
        return  # طرح تازه از قبل هست

    legacy = bool(existing)
    if legacy:
        # جدول ۰۱۳ کنار گذاشته می‌شود؛ نام کلید اصلی (ایندکس terms_acceptances_pkey) و کلیدهای خارجی‌اش هم
        # عوض می‌شود تا با نام‌های جدول تازه برخورد نکند.
        op.execute(f"ALTER TABLE {TABLE} RENAME TO {LEGACY}")
        _rename_legacy_objects(LEGACY, TABLE, LEGACY)

    op.create_table(
        TABLE,
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("terms_id", sa.String(64), nullable=True),
        sa.Column("via", sa.String(20), nullable=False, server_default="console"),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(500), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "version", name="uq_terms_acceptance_user_version"),
    )
    op.create_index("ix_terms_acceptances_user_id", TABLE, ["user_id"])

    if legacy:
        op.execute(f"""
            INSERT INTO {TABLE} (id, user_id, version, terms_id, via, ip_address, user_agent, accepted_at)
            SELECT a.id, a.user_id, left(v.version, 40), a.terms_id::text, 'legacy',
                   a.source_ip, left(a.user_agent, 500), coalesce(a.accepted_at, now())
              FROM {LEGACY} a
              JOIN terms_versions v ON v.id = a.terms_id
            ON CONFLICT (user_id, version) DO NOTHING
        """)


def downgrade() -> None:
    op.drop_index("ix_terms_acceptances_user_id", table_name=TABLE)
    op.drop_table(TABLE)
    if _columns(LEGACY):
        op.execute(f"ALTER TABLE {LEGACY} RENAME TO {TABLE}")
        _rename_legacy_objects(TABLE, LEGACY, TABLE)
