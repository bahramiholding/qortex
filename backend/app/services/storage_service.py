
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

from app.core.upload_limits import DOC_TYPES, profile

MAX_FILE_SIZE = profile("proposal").max_bytes

ALLOWED_TYPES: dict[str, str] = dict(DOC_TYPES)


def sanitize_filename(name: str) -> str:
    name = Path(name).name
    name = re.sub(r"[^\w\-. ]", "_", name)
    name = name.strip(". ")
    return name[:200] or "file"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_upload(content: bytes, mime_type: str, filename: str,
                    kind: str = "proposal") -> None:
    from app.core.upload_limits import validate_or_raise
    validate_or_raise(content, mime_type, filename, kind)


class LocalStorageBackend:
    def __init__(self):
        self.base = Path(settings.local_storage_path)
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.base / key).resolve()
        # v8.3.8 (ممیزی QX-SEC-07): مقایسهٔ پیشوندیِ رشته «/app/storage-x/…» را هم درون «/app/storage» می‌دانست
        if not p.is_relative_to(self.base.resolve()):
            raise ValueError("مسیر فایل نامعتبر است")
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    async def upload(self, key: str, content: bytes, mime_type: str) -> str:
        path = self._path(key)
        path.write_bytes(content)
        logger.info("file uploaded to local storage", extra={"key": key, "size": len(content)})
        return key

    async def download(self, key: str) -> bytes:
        path = self._path(key)
        if not path.exists():
            raise FileNotFoundError(f"فایل '{key}' یافت نشد")
        return path.read_bytes()

    async def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()

    async def get_url(self, key: str, expires_in: int = 3600) -> str:
        return f"/api/v1/documents/{key}/download"

    async def exists(self, key: str) -> bool:
        return self._path(key).exists()


class S3StorageBackend:
    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                import os

                import boto3
                # v8.3.9 (QX-ARCH-02): ذخیره‌ساز شیء سازگار با S3 (ابرآروان، پارس‌پک، MinIO…) نشانی خودش را می‌خواهد
                self._client = boto3.client(
                    "s3",
                    region_name=settings.aws_region,
                    aws_access_key_id=settings.aws_access_key_id,
                    aws_secret_access_key=settings.aws_secret_access_key,
                    endpoint_url=(os.environ.get("AWS_ENDPOINT_URL") or "").strip() or None,
                )
            except ImportError:
                raise RuntimeError("boto3 نصب نیست: pip install boto3")
        return self._client

    async def upload(self, key: str, content: bytes, mime_type: str) -> str:
        import asyncio
        client = self._get_client()
        await asyncio.to_thread(
            client.put_object,
            Bucket=settings.aws_bucket_name,
            Key=key,
            Body=content,
            ContentType=mime_type,
            ServerSideEncryption="AES256",
        )
        logger.info("file uploaded to S3", extra={"key": key, "size": len(content)})
        return key

    async def download(self, key: str) -> bytes:
        import asyncio
        client = self._get_client()
        response = await asyncio.to_thread(
            client.get_object,
            Bucket=settings.aws_bucket_name,
            Key=key,
        )
        return response["Body"].read()

    async def delete(self, key: str) -> None:
        import asyncio
        client = self._get_client()
        await asyncio.to_thread(
            client.delete_object,
            Bucket=settings.aws_bucket_name,
            Key=key,
        )

    async def get_url(self, key: str, expires_in: int = 3600) -> str:
        import asyncio
        client = self._get_client()
        url = await asyncio.to_thread(
            client.generate_presigned_url,
            "get_object",
            Params={"Bucket": settings.aws_bucket_name, "Key": key},
            ExpiresIn=expires_in,
        )
        return url

    async def exists(self, key: str) -> bool:
        import asyncio
        try:
            client = self._get_client()
            await asyncio.to_thread(
                client.head_object,
                Bucket=settings.aws_bucket_name,
                Key=key,
            )
            return True
        except Exception:
            return False


class StorageService:

    def __init__(self):
        if settings.storage_backend == "s3":
            self._backend = S3StorageBackend()
        else:
            self._backend = LocalStorageBackend()

    def _make_key(self, org_id: str, filename: str, mime_type: str) -> str:
        now = datetime.now(UTC)
        ext = ALLOWED_TYPES.get(mime_type, ".bin")
        unique_id = uuid.uuid4().hex
        safe_name = sanitize_filename(filename)
        stem = Path(safe_name).stem[:50]
        return f"{org_id}/{now.year}/{now.month:02d}/{unique_id}_{stem}{ext}"

    async def upload(
        self,
        content: bytes,
        original_filename: str,
        mime_type: str,
        org_id: str,
        kind: str = "proposal",
    ) -> dict:
        validate_upload(content, mime_type, original_filename, kind)

        key = self._make_key(org_id, original_filename, mime_type)
        checksum = compute_sha256(content)

        await self._backend.upload(key, content, mime_type)

        return {
            "storage_key": key,
            "checksum_sha256": checksum,
            "file_size_bytes": len(content),
            "mime_type": mime_type,
            "original_filename": sanitize_filename(original_filename),
            "storage_backend": settings.storage_backend,
        }

    async def download(self, key: str) -> bytes:
        return await self._backend.download(key)

    async def delete(self, key: str) -> None:
        await self._backend.delete(key)

    async def get_download_url(self, key: str, expires_in: int = 3600) -> str:
        return await self._backend.get_url(key, expires_in)

    async def verify_integrity(self, key: str, expected_checksum: str) -> bool:
        try:
            content = await self._backend.download(key)
            actual = compute_sha256(content)
            return actual == expected_checksum
        except Exception:
            return False


storage_service = StorageService()
