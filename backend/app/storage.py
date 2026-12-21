from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator, Protocol


class StorageUnavailableError(Exception):
    pass


class ObjectStorage(Protocol):
    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def get_object(self, key: str) -> bytes: ...
    def iter_object(self, key: str, chunk_size: int = 65536) -> Iterator[bytes]: ...
    def delete_object(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...


class InMemoryStorage:
    """In-memory S3 stub used in unit tests and offline runs."""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}
        self.fail_on_delete: bool = False

    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self._objects[key] = data

    def get_object(self, key: str) -> bytes:
        return self._objects[key]

    def iter_object(self, key: str, chunk_size: int = 65536) -> Iterator[bytes]:
        data = self._objects[key]
        for idx in range(0, len(data), chunk_size):
            yield data[idx : idx + chunk_size]

    def delete_object(self, key: str) -> None:
        if self.fail_on_delete:
            raise StorageUnavailableError("Хранилище Garage временно недоступно")
        self._objects.pop(key, None)

    def exists(self, key: str) -> bool:
        return key in self._objects


class LocalDiskStorage:
    """Filesystem storage option for simple local development without Garage."""

    def __init__(self, base_dir: str) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        target = (self.base_dir / key).resolve()
        if not target.is_relative_to(self.base_dir) or target == self.base_dir:
            raise ValueError("Недопустимый ключ объекта")
        return target

    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def get_object(self, key: str) -> bytes:
        return self._resolve(key).read_bytes()

    def iter_object(self, key: str, chunk_size: int = 65536) -> Iterator[bytes]:
        path = self._resolve(key)
        with path.open("rb") as fh:
            while chunk := fh.read(chunk_size):
                yield chunk

    def delete_object(self, key: str) -> None:
        path = self._resolve(key)
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise StorageUnavailableError("Не удалось удалить локальный файл") from exc

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()


class GarageS3Storage:
    """S3-compatible object storage adapter for Garage."""

    def __init__(
        self,
        endpoint_url: str,
        region_name: str,
        bucket: str,
        access_key: str,
        secret_key: str,
    ) -> None:
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=region_name,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(
                s3={"addressing_style": "path"},
                retries={"max_attempts": 2},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        except Exception as exc:
            raise StorageUnavailableError(f"Ошибка загрузки файла в Garage: {exc}") from exc

    def get_object(self, key: str) -> bytes:
        try:
            resp = self.client.get_object(Bucket=self.bucket, Key=key)
            return resp["Body"].read()
        except Exception as exc:
            raise StorageUnavailableError(f"Ошибка чтения файла из Garage: {exc}") from exc

    def iter_object(self, key: str, chunk_size: int = 65536) -> Iterator[bytes]:
        try:
            resp = self.client.get_object(Bucket=self.bucket, Key=key)
            body = resp["Body"]
            try:
                while chunk := body.read(chunk_size):
                    yield chunk
            finally:
                body.close()
        except Exception as exc:
            raise StorageUnavailableError(f"Ошибка потокового чтения из Garage: {exc}") from exc

    def delete_object(self, key: str) -> None:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as exc:
            raise StorageUnavailableError(f"Хранилище Garage временно недоступно: {exc}") from exc

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False
