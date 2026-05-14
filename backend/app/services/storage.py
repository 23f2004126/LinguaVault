from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.config import get_settings


@dataclass
class StoredObject:
    key: str
    display_reference: str


class StorageService:
    def save_bytes(self, *, key: str, content: bytes, content_type: Optional[str] = None) -> StoredObject:
        raise NotImplementedError

    def save_text(self, *, key: str, text: str, content_type: str = "text/plain; charset=utf-8") -> StoredObject:
        return self.save_bytes(key=key, content=text.encode("utf-8"), content_type=content_type)

    def read_bytes(self, *, key: str) -> bytes:
        raise NotImplementedError

    def read_text(self, *, key: str) -> str:
        return self.read_bytes(key=key).decode("utf-8", errors="ignore")

    def exists(self, *, key: str) -> bool:
        raise NotImplementedError

    def local_path(self, *, key: str) -> Optional[Path]:
        return None


class LocalStorageService(StorageService):
    def __init__(self, *, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        normalized = key.strip("/").replace("..", "")
        path = self.base_dir / normalized
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def save_bytes(self, *, key: str, content: bytes, content_type: Optional[str] = None) -> StoredObject:
        path = self._path_for(key)
        path.write_bytes(content)
        return StoredObject(key=key, display_reference=key)

    def read_bytes(self, *, key: str) -> bytes:
        return self._path_for(key).read_bytes()

    def exists(self, *, key: str) -> bool:
        return self._path_for(key).exists()

    def local_path(self, *, key: str) -> Optional[Path]:
        path = self._path_for(key)
        return path if path.exists() else None


class S3StorageService(StorageService):
    def __init__(
        self,
        *,
        bucket: str,
        prefix: str = "",
        region: str = "",
        endpoint_url: str = "",
        access_key_id: str = "",
        secret_access_key: str = "",
    ) -> None:
        try:
            import boto3  # type: ignore
        except ImportError as exc:
            raise RuntimeError("boto3 is required for STORAGE_BACKEND=s3") from exc

        session_kwargs = {}
        if access_key_id and secret_access_key:
            session_kwargs = {
                "aws_access_key_id": access_key_id,
                "aws_secret_access_key": secret_access_key,
            }

        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self.client = boto3.client(
            "s3",
            region_name=region or None,
            endpoint_url=endpoint_url or None,
            **session_kwargs,
        )

    def _object_key(self, key: str) -> str:
        clean_key = key.strip("/")
        if self.prefix:
            return f"{self.prefix}/{clean_key}"
        return clean_key

    def save_bytes(self, *, key: str, content: bytes, content_type: Optional[str] = None) -> StoredObject:
        object_key = self._object_key(key)
        extra_args = {"ContentType": content_type} if content_type else {}
        self.client.put_object(Bucket=self.bucket, Key=object_key, Body=content, **extra_args)
        return StoredObject(key=key, display_reference=f"s3://{self.bucket}/{object_key}")

    def read_bytes(self, *, key: str) -> bytes:
        object_key = self._object_key(key)
        response = self.client.get_object(Bucket=self.bucket, Key=object_key)
        return response["Body"].read()

    def exists(self, *, key: str) -> bool:
        object_key = self._object_key(key)
        try:
            self.client.head_object(Bucket=self.bucket, Key=object_key)
            return True
        except Exception:
            return False


def build_storage_service() -> StorageService:
    settings = get_settings()
    backend = settings.storage_backend.lower()
    if backend == "s3":
        return S3StorageService(
            bucket=settings.s3_bucket,
            prefix=settings.s3_prefix,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    return LocalStorageService(base_dir=settings.storage_dir)
