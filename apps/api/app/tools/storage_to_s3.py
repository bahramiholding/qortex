"""انتقال پرونده‌های بارگذاری‌شده از دیسک سرور به ذخیره‌ساز شیء سازگار با S3 (v8.3.9، ممیزی QX-ARCH-02).

پیش از گذاشتن STORAGE_BACKEND=s3 در apps/api/.env اجرا شود؛ وگرنه پیوست‌ها و عکس‌های قبلی دیگر پیدا نمی‌شوند.
تنظیمات سطل (AWS_BUCKET_NAME، AWS_ENDPOINT_URL، کلیدها) از همان apps/api/.env خوانده می‌شود.

    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.storage_to_s3           # فقط پیش‌نمایش
    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.storage_to_s3 --apply   # بارگذاری

پرونده‌ای که با همان اندازه در سطل هست دوباره فرستاده نمی‌شود (اجرای دوباره بی‌خطر است). هیچ پرونده‌ای از دیسک
پاک نمی‌شود. خروجی ۰ = همهٔ پرونده‌ها در سطل هستند؛ ۱ = هنوز پرونده‌ای مانده یا خطا رخ داده.
"""
from __future__ import annotations

import argparse
import mimetypes
import sys
from pathlib import Path


def _size_in_bucket(client, bucket: str, key: str) -> int | None:
    try:
        return int(client.head_object(Bucket=bucket, Key=key)["ContentLength"])
    except Exception:
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="بارگذاری واقعی (بی آن فقط پیش‌نمایش)")
    args = ap.parse_args(argv)

    from app.core.config import settings
    from app.services.storage_service import S3StorageBackend

    base = Path(settings.local_storage_path).resolve()
    if not base.is_dir():
        print(f"✗ پوشهٔ پرونده‌ها پیدا نشد: {base}")
        return 1
    if not settings.aws_bucket_name or not settings.aws_access_key_id:
        print("✗ AWS_BUCKET_NAME و کلیدهای سطل در apps/api/.env تنظیم نشده‌اند")
        return 1
    client = S3StorageBackend()._get_client()
    bucket = settings.aws_bucket_name

    files = sorted(p for p in base.rglob("*") if p.is_file())
    have = todo = failed = 0
    total = 0
    for p in files:
        key = p.relative_to(base).as_posix()
        size = p.stat().st_size
        total += size
        if _size_in_bucket(client, bucket, key) == size:
            have += 1
            continue
        if not args.apply:
            todo += 1
            continue
        try:
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            client.upload_file(str(p), bucket, key, ExtraArgs={"ContentType": ctype})
            if _size_in_bucket(client, bucket, key) == size:
                have += 1
            else:
                failed += 1
                print(f"  ✗ پس از بارگذاری اندازه نمی‌خواند: {key}")
        except Exception as exc:   # یک پرونده نباید بقیه را متوقف کند
            failed += 1
            print(f"  ✗ {key}: {type(exc).__name__}")

    print(f"پرونده‌ها: {len(files)} ({total / 1_048_576:.1f} MB) · در سطل: {have} · مانده: {todo} · ناموفق: {failed}")
    if not args.apply and todo:
        print("پیش‌نمایش؛ برای بارگذاری همین فرمان را با --apply اجرا کنید.")
        return 1
    if failed or have != len(files):
        print("✗ هنوز همهٔ پرونده‌ها در سطل نیستند — STORAGE_BACKEND را عوض نکنید.")
        return 1
    print("✓ همهٔ پرونده‌ها در سطل هستند. حالا STORAGE_BACKEND=s3 را بگذارید و sudo bash update.sh.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
