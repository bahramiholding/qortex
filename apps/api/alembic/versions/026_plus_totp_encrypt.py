"""رمزنگاری راز ورود دومرحله‌ای (users.totp_secret و totp_secret_pending) — app/core/totp_vault.py.

داده‌محور است و ستون تازه نمی‌خواهد (هر دو ستون Text‌اند). ردیف‌های از قبل رمزنگاری‌شده دست نمی‌خورند،
پس اجرای دوباره بی‌خطر است. downgrade متن ساده را برمی‌گرداند (فقط برای بازگشت اضطراری)."""
import sqlalchemy as sa
from alembic import op

revision = "026_plus_totp_encrypt"
down_revision = "025_plus_payback_years"
branch_labels = None
depends_on = None

_SELECT = sa.text(
    "SELECT id, totp_secret, totp_secret_pending FROM users "
    "WHERE totp_secret IS NOT NULL OR totp_secret_pending IS NOT NULL"
)
_UPDATE = sa.text("UPDATE users SET totp_secret = :s, totp_secret_pending = :p WHERE id = :id")


def _apply(fn) -> int:
    bind = op.get_bind()
    n = 0
    for uid, s, p in bind.execute(_SELECT).fetchall():
        ns, np_ = fn(s), fn(p)
        if (ns, np_) != (s, p):
            bind.execute(_UPDATE, {"s": ns, "p": np_, "id": uid})
            n += 1
    return n


def upgrade() -> None:
    from app.core import totp_vault
    n = _apply(totp_vault.seal)
    print(f"  totp: {n} حساب رمزنگاری شد")


def downgrade() -> None:
    from app.core import totp_vault
    _apply(totp_vault.open_secret)
