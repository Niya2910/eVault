"""Tests for domain validators."""

import uuid

import pytest

from app.domain.validators import (
    EmailValidator,
    FullNameValidator,
    PhoneValidator,
    UUIDValidator,
)


class TestUUIDValidator:
    def test_is_valid(self) -> None:
        assert UUIDValidator.is_valid(str(uuid.uuid4())) is True
        assert UUIDValidator.is_valid("not-a-uuid") is False

    def test_normalize_accepts_uuid_object(self) -> None:
        u = uuid.uuid4()
        assert UUIDValidator.normalize(u) == u

    def test_normalize_rejects_invalid(self) -> None:
        with pytest.raises(ValueError):
            UUIDValidator.normalize("nope")


class TestEmailValidator:
    def test_is_valid(self) -> None:
        assert EmailValidator.is_valid("Ada@Example.com") is True
        assert EmailValidator.is_valid("bad") is False

    def test_normalize(self) -> None:
        assert EmailValidator.normalize(" Ada@Example.COM ") == "ada@example.com"


class TestPhoneValidator:
    def test_is_valid(self) -> None:
        assert PhoneValidator.is_valid("+919876543210") is True
        assert PhoneValidator.is_valid("123") is False

    def test_normalize(self) -> None:
        assert PhoneValidator.normalize("  +919876543210 ") == "+919876543210"


class TestFullNameValidator:
    def test_is_valid(self) -> None:
        assert FullNameValidator.is_valid("Ada Lovelace") is True
        assert FullNameValidator.is_valid("") is False

    def test_normalize_collapses_spaces(self) -> None:
        assert FullNameValidator.normalize("  Ada   Lovelace ") == "Ada Lovelace"
