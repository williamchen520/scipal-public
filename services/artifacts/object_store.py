"""Object storage adapters for artifact payloads (P1-1).

Postgres bytea remains the compatibility path. New writes can use a local
filesystem or an S3-compatible store (MinIO). Payload bytes never leave the
configured storage boundary through this module.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

SAFE_ID = re.compile(r"[^A-Za-z0-9_.-]+")


class ObjectStoreError(RuntimeError):
    pass


def safe_id(value: str) -> str:
    text = SAFE_ID.sub("_", str(value or "").strip())
    if not text or text in {".", ".."}:
        raise ObjectStoreError("invalid object identifier")
    return text


def artifact_key(artifact_id: str, sha256: str, workspace_id: str = "") -> str:
    workspace = str(workspace_id or "").strip()
    if workspace:
        return f"tenants/{safe_id(workspace)}/artifacts/{safe_id(artifact_id)}/{safe_id(sha256)}"
    return f"artifacts/{safe_id(artifact_id)}/{safe_id(sha256)}"


class ObjectStorePort(Protocol):
    kind: str

    def put(self, key: str, data: bytes, media_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...


class LocalObjectStore:
    kind = "local"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()

    def _path(self, key: str) -> Path:
        if not key or Path(key).is_absolute():
            raise ObjectStoreError("object key must be relative")
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ObjectStoreError("object key escapes the local root")
        return path

    def put(self, key: str, data: bytes, media_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise ObjectStoreError(f"object not found: {key}")
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()


@dataclass(frozen=True)
class S3Config:
    bucket: str
    prefix: str = ""
    endpoint_url: str = ""
    region: str = ""
    access_key: str = ""
    secret_key: str = ""
    sse: str = ""


class S3ObjectStore:
    kind = "s3"

    def __init__(self, config: S3Config) -> None:
        if not config.bucket.strip():
            raise ObjectStoreError("SCIPAL_OBJECT_STORE_S3_BUCKET is required")
        self.config = config

    def _key(self, key: str) -> str:
        prefix = self.config.prefix.strip("/")
        return f"{prefix}/{key}" if prefix else key

    def _client(self):
        try:
            import boto3
        except ImportError as exc:
            raise ObjectStoreError("boto3 is required for SCIPAL_OBJECT_STORE=s3") from exc
        kwargs = {}
        if self.config.endpoint_url:
            kwargs["endpoint_url"] = self.config.endpoint_url
        if self.config.region:
            kwargs["region_name"] = self.config.region
        if self.config.access_key:
            kwargs["aws_access_key_id"] = self.config.access_key
        if self.config.secret_key:
            kwargs["aws_secret_access_key"] = self.config.secret_key
        return boto3.client("s3", **kwargs)

    def put(self, key: str, data: bytes, media_type: str) -> None:
        kwargs = {
            "Bucket": self.config.bucket,
            "Key": self._key(key),
            "Body": data,
            "ContentType": media_type or "application/octet-stream",
        }
        if self.config.sse:
            kwargs["ServerSideEncryption"] = self.config.sse
        self._client().put_object(**kwargs)

    def get(self, key: str) -> bytes:
        try:
            response = self._client().get_object(Bucket=self.config.bucket, Key=self._key(key))
        except Exception as exc:  # boto3 ClientError without importing it
            raise ObjectStoreError(f"object not found or unreadable: {key}") from exc
        return response["Body"].read()

    def delete(self, key: str) -> None:
        self._client().delete_object(Bucket=self.config.bucket, Key=self._key(key))

    def exists(self, key: str) -> bool:
        try:
            self._client().head_object(Bucket=self.config.bucket, Key=self._key(key))
            return True
        except Exception:
            return False


def _env(name: str, default: str = "") -> str:
    return str(os.environ.get(name, default) or "").strip()


def object_store_for_kind(kind: str):
    kind = str(kind or "").strip().lower()
    if kind == "local":
        return LocalObjectStore(_env("SCIPAL_OBJECT_STORE_LOCAL_ROOT", "data/artifact-objects"))
    if kind in {"s3", "minio"}:
        return S3ObjectStore(S3Config(
            bucket=_env("SCIPAL_OBJECT_STORE_S3_BUCKET"),
            prefix=_env("SCIPAL_OBJECT_STORE_S3_PREFIX", "scipal"),
            endpoint_url=_env("SCIPAL_OBJECT_STORE_S3_ENDPOINT"),
            region=_env("SCIPAL_OBJECT_STORE_S3_REGION"),
            access_key=_env("SCIPAL_OBJECT_STORE_S3_ACCESS_KEY"),
            secret_key=_env("SCIPAL_OBJECT_STORE_S3_SECRET_KEY"),
            sse=_env("SCIPAL_OBJECT_STORE_S3_SSE"),
        ))
    raise ObjectStoreError(f"unsupported object store: {kind!r}")


def configured_store():
    kind = _env("SCIPAL_OBJECT_STORE", "postgres").lower()
    if kind in {"", "postgres", "database", "bytea"}:
        return None
    return object_store_for_kind(kind)
