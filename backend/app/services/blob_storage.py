"""Private blob storage backends for local development and S3-compatible buckets."""

import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from typing import Protocol

from ..core.config import get_processed_root, get_upload_root, settings


class BlobStorageError(Exception):
    """Raised when a private blob cannot be stored or retrieved safely."""


class BlobStorage(Protocol):
    remote: bool

    def put_file(self, source: Path, key: str) -> None: ...

    def delete(self, key: str) -> None: ...

    def materialize(self, key: str, temporary_root: Path) -> Path: ...


def _safe_key(key: str) -> str:
    path = Path(key)
    if path.is_absolute() or ".." in path.parts or "\\" in key:
        raise BlobStorageError("The storage key is invalid.")
    return path.as_posix()


class LocalBlobStorage:
    remote = False

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        candidate = (self.root / _safe_key(key)).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise BlobStorageError("The storage key is invalid.") from exc
        return candidate

    def put_file(self, source: Path, key: str) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def materialize(self, key: str, temporary_root: Path) -> Path:
        path = self._path(key)
        if not path.is_file():
            raise BlobStorageError("The stored document is unavailable.")
        return path


class S3BlobStorage:
    remote = True

    def __init__(self) -> None:
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise BlobStorageError("S3 storage requires the boto3 dependency.") from exc
        if not all(
            (
                settings.s3_endpoint_url,
                settings.s3_bucket,
                settings.s3_access_key_id,
                settings.s3_secret_access_key,
            )
        ):
            raise BlobStorageError("S3 storage is not configured.")
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            config=Config(s3={"addressing_style": "virtual"}),
        )

    def put_file(self, source: Path, key: str) -> None:
        try:
            self.client.upload_file(str(source), self.bucket, _safe_key(key))
        except Exception as exc:
            raise BlobStorageError("The object could not be uploaded safely.") from exc

    def delete(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=_safe_key(key))
        except Exception as exc:
            raise BlobStorageError("The object could not be deleted safely.") from exc

    def materialize(self, key: str, temporary_root: Path) -> Path:
        temporary_root.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".download-{hashlib.sha256(key.encode()).hexdigest()}-",
            suffix=".tmp",
            dir=temporary_root,
        )
        os.close(file_descriptor)
        path = Path(temporary_name)
        try:
            self.client.download_file(self.bucket, _safe_key(key), str(path))
            return path
        except Exception as exc:
            path.unlink(missing_ok=True)
            raise BlobStorageError("The stored object is unavailable.") from exc


def get_blob_storage(kind: str) -> BlobStorage:
    """Return the configured backend for original or processed private blobs."""

    if settings.storage_backend.lower() == "s3":
        return S3BlobStorage()
    return LocalBlobStorage(get_upload_root() if kind == "uploads" else get_processed_root())
