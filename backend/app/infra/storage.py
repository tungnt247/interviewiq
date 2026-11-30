import asyncio
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import Settings, get_settings


class BlobStore(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def get(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...


class LocalBlobStore:
    def __init__(self, root: str) -> None:
        self._root = Path(root)

    def _path(self, key: str) -> Path:
        p = (self._root / key).resolve()
        if self._root.resolve() not in p.parents:
            raise ValueError("Invalid blob key")
        return p

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        p = self._path(key)

        def _write() -> None:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

        await asyncio.to_thread(_write)

    async def get(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._path(key).unlink, True)


class S3BlobStore:
    """S3 / MinIO. Files are private; serve them via short-lived presigned URLs."""

    def __init__(self, s: Settings) -> None:
        import aioboto3  # optional dependency

        self._session = aioboto3.Session()
        self._bucket = s.s3_bucket
        self._endpoint = s.s3_endpoint_url

    def _client(self):
        return self._session.client("s3", endpoint_url=self._endpoint)

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        async with self._client() as s3:
            await s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )

    async def get(self, key: str) -> bytes:
        async with self._client() as s3:
            obj = await s3.get_object(Bucket=self._bucket, Key=key)
            return await obj["Body"].read()

    async def delete(self, key: str) -> None:
        async with self._client() as s3:
            await s3.delete_object(Bucket=self._bucket, Key=key)


@lru_cache
def get_blob_store() -> BlobStore:
    s = get_settings()
    return S3BlobStore(s) if s.storage_backend == "s3" else LocalBlobStore(s.storage_local_dir)
