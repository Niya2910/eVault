"""Test doubles for Vault service storage."""

from minio.error import S3Error

from app.domain.exceptions import StorageError
from app.infrastructure.storage.storage_adapter import StorageAdapter

NotFound = S3Error


class FakeStorageAdapter(StorageAdapter):
    """In-memory StorageAdapter used only in tests."""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}

    def upload(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self._objects[key] = data

    def download(self, key: str) -> bytes:
        return self._objects[key]

    def exists(self, key: str) -> bool:
        return key in self._objects

    def delete(self, key: str) -> bool:
        return self._objects.pop(key, None) is not None

    def list_keys(self) -> list[str]:
        return list(self._objects.keys())


class FailingStorageAdapter(StorageAdapter):
    """StorageAdapter that always raises StorageError to test the error path."""

    def upload(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        raise StorageError("boom")

    def download(self, key: str) -> None:
        raise StorageError("boom")

    def exists(self, key: str) -> bool:
        return True

    def delete(self, key: str) -> bool:
        return False

    def list_keys(self) -> list[str]:
        return []


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def close(self) -> None:
        return None

    def release_conn(self) -> None:
        return None


class _FakeObjectList:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def __iter__(self):
        return iter(type("Obj", (), {"object_name": k}) for k in self._keys)


class RecordingMinioClient:
    """Fake minio client that records calls for MinioStorageAdapter unit tests."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []
        self.objects: dict[str, bytes] = {}
        self.buckets: set[str] = set()

    def bucket_exists(self, bucket: str) -> bool:
        self.calls.append(("bucket_exists", (bucket,)))
        return bucket in self.buckets

    def make_bucket(self, bucket: str) -> None:
        self.calls.append(("make_bucket", (bucket,)))
        self.buckets.add(bucket)

    def put_object(self, bucket: str, key: str, data, length: int, content_type: str) -> None:
        self.calls.append(("put_object", (bucket, key, length, content_type)))
        self.buckets.add(bucket)
        self.objects[key] = data.read()

    def get_object(self, bucket: str, key: str) -> _FakeResponse:
        self.calls.append(("get_object", (bucket, key)))
        if key not in self.objects:
            raise _no_such_key(bucket, key)
        return _FakeResponse(self.objects[key])

    def stat_object(self, bucket: str, key: str) -> dict[str, object]:
        self.calls.append(("stat_object", (bucket, key)))
        if key not in self.objects:
            raise _no_such_key(bucket, key)
        return {}

    def remove_object(self, bucket: str, key: str) -> None:
        self.calls.append(("remove_object", (bucket, key)))
        self.objects.pop(key, None)

    def list_objects(self, bucket: str, recursive: bool = False) -> _FakeObjectList:
        return _FakeObjectList(list(self.objects.keys()))


def _no_such_key(bucket: str, key: str) -> S3Error:
    return S3Error(
        response=None,
        code="NoSuchKey",
        message="Not Found",
        resource=f"/{bucket}/{key}",
        request_id="fake",
        host_id="fake",
        bucket_name=bucket,
        object_name=key,
    )
