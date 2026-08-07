"""Unit tests for the MinioStorageAdapter using a recording fake client."""

import pytest

from app.infrastructure.storage.min_storage import MinioStorageAdapter
from tests.fakes import RecordingMinioClient


@pytest.fixture
def adapter() -> tuple[MinioStorageAdapter, RecordingMinioClient]:
    client = RecordingMinioClient()
    adapter = MinioStorageAdapter("localhost:9000", "ak", "sk", "testbucket")
    adapter._client = client
    return adapter, client


def test_upload_creates_bucket_and_object(
    adapter: tuple[MinioStorageAdapter, RecordingMinioClient],
) -> None:
    storage, client = adapter
    storage.upload("dir/a.bin", b"encrypted-bytes", "application/octet-stream")

    assert "testbucket" in client.buckets
    assert client.objects["dir/a.bin"] == b"encrypted-bytes"
    assert ("make_bucket", ("testbucket",)) in client.calls


def test_download_returns_bytes(adapter: tuple[MinioStorageAdapter, RecordingMinioClient]) -> None:
    storage, client = adapter
    client.objects["a.bin"] = b"payload"
    assert storage.download("a.bin") == b"payload"


def test_exists_true_and_false(adapter: tuple[MinioStorageAdapter, RecordingMinioClient]) -> None:
    storage, client = adapter
    client.objects["a.bin"] = b"x"
    assert storage.exists("a.bin") is True
    assert storage.exists("missing.bin") is False


def test_delete_returns_bool(adapter: tuple[MinioStorageAdapter, RecordingMinioClient]) -> None:
    storage, client = adapter
    client.objects["a.bin"] = b"x"
    assert storage.delete("a.bin") is True
    assert storage.delete("a.bin") is False


def test_list_keys(adapter: tuple[MinioStorageAdapter, RecordingMinioClient]) -> None:
    storage, client = adapter
    client.objects["a.bin"] = b"1"
    client.objects["b.bin"] = b"2"
    assert sorted(storage.list_keys()) == ["a.bin", "b.bin"]
