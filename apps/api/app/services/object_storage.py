import asyncio
import logging
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

logger = logging.getLogger("deadline_zero.storage")


def is_object_storage_configured() -> bool:
    return bool(
        settings.s3_endpoint_url
        and settings.s3_bucket
        and settings.s3_access_key_id
        and settings.s3_secret_access_key
    )


def _create_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        region_name=settings.s3_region or "auto",
        config=Config(signature_version="s3v4"),
    )


async def store_student_file(
    *,
    user_id: str,
    doc_id: str,
    ext: str,
    content: bytes,
    content_type: str,
) -> tuple[str, str | None, str | None]:
    """Store file in private R2/S3 bucket if configured, else local disk.

    Returns (storage_provider, storage_path, object_key).
    """
    object_key = f"students/{user_id}/{doc_id}{ext}"
    if is_object_storage_configured():
        def _put():
            client = _create_s3_client()
            client.put_object(
                Bucket=settings.s3_bucket,
                Key=object_key,
                Body=content,
                ContentType=content_type,
            )

        await asyncio.to_thread(_put)
        return "r2", None, object_key

    base_dir = Path(settings.storage_dir).resolve() / "students" / user_id
    base_dir.mkdir(parents=True, exist_ok=True)
    target = base_dir / f"{doc_id}{ext}"
    target.write_bytes(content)
    return "local", str(target), object_key


async def read_student_file(*, storage_provider: str, storage_path: str | None, object_key: str | None) -> bytes | None:
    if storage_provider == "r2" and object_key and is_object_storage_configured():
        def _get() -> bytes:
            client = _create_s3_client()
            obj = client.get_object(Bucket=settings.s3_bucket, Key=object_key)
            return obj["Body"].read()

        try:
            return await asyncio.to_thread(_get)
        except (BotoCoreError, ClientError, OSError) as exc:
            logger.warning("Failed reading R2 object %s: %s", object_key, exc)
            return None

    if storage_path:
        path = Path(storage_path)
        if path.is_file():
            return path.read_bytes()
    return None


async def delete_student_file(*, storage_provider: str, storage_path: str | None, object_key: str | None) -> None:
    if storage_provider == "r2" and object_key and is_object_storage_configured():
        def _delete() -> None:
            client = _create_s3_client()
            client.delete_object(Bucket=settings.s3_bucket, Key=object_key)

        try:
            await asyncio.to_thread(_delete)
        except (BotoCoreError, ClientError, OSError) as exc:
            logger.warning("Failed deleting R2 object %s: %s", object_key, exc)
    if storage_path:
        path = Path(storage_path)
        if path.is_file():
            path.unlink()
