"""Unit tests for the EncryptionService (AES-256-GCM)."""

import pytest

from app.services.encryption_service import (
    ALGORITHM_NAME,
    EncryptedResult,
    EncryptionService,
)

KEY = b"0123456789abcdef0123456789abcdef"


def test_encrypt_returns_algorithm_nonce_and_ciphertext() -> None:
    service = EncryptionService(KEY)
    result = service.encrypt(b"plaintext")

    assert isinstance(result, EncryptedResult)
    assert result.algorithm == ALGORITHM_NAME
    assert result.nonce
    assert result.ciphertext != b"plaintext"


def test_encrypt_is_nondeterministic_due_to_random_nonce() -> None:
    service = EncryptionService(KEY)
    first = service.encrypt(b"same data")
    second = service.encrypt(b"same data")
    assert first.nonce != second.nonce
    assert first.ciphertext != second.ciphertext


def test_ciphertext_differs_from_plaintext() -> None:
    service = EncryptionService(KEY)
    plaintext = b"top secret legal document"
    blob = service.encrypt_to_blob(plaintext)
    assert plaintext not in blob


def test_decrypt_roundtrips() -> None:
    service = EncryptionService(KEY)
    plaintext = b"legal record bytes"
    assert service.decrypt_blob(service.encrypt_to_blob(plaintext)) == plaintext


def test_wrong_key_cannot_decrypt() -> None:
    service = EncryptionService(KEY)
    other = EncryptionService(b"ffffffffffffffffffffffffffffffff")
    blob = service.encrypt_to_blob(b"secret")
    with pytest.raises(ValueError):
        other.decrypt_blob(blob)


def test_invalid_key_length_rejected() -> None:
    with pytest.raises(ValueError):
        EncryptionService(b"short")


def test_from_env_key_derives_32_byte_key() -> None:
    service = EncryptionService.from_env_key("some-env-secret")
    assert service.algorithm == ALGORITHM_NAME


def test_from_env_key_accepts_hex_32byte_key() -> None:
    key_hex = KEY.hex().upper()
    service = EncryptionService.from_env_key(key_hex)
    assert service.decrypt_blob(service.encrypt_to_blob(b"x")) == b"x"
