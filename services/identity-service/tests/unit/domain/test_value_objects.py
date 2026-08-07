"""Tests for domain value objects and validators."""

import uuid

import pytest

from app.domain.value_objects import (
    Email,
    FullName,
    OrganizationId,
    PermissionId,
    PhoneNumber,
    RoleId,
    SessionId,
    UserId,
)


class TestIds:
    def test_valid_uuid_accepted(self) -> None:
        raw = str(uuid.uuid4())
        assert UserId(raw).value == uuid.UUID(raw)

    def test_invalid_uuid_rejected(self) -> None:
        with pytest.raises(ValueError):
            UserId("not-a-uuid")

    def test_ids_are_hashable(self) -> None:
        ids = [UserId(str(uuid.uuid4())), OrganizationId(str(uuid.uuid4()))]
        assert len(set(ids)) == 2

    def test_all_id_types_validate(self) -> None:
        raw = str(uuid.uuid4())
        assert RoleId(raw).value == uuid.UUID(raw)
        assert PermissionId(raw).value == uuid.UUID(raw)
        assert SessionId(raw).value == uuid.UUID(raw)


class TestEmail:
    def test_valid_email_normalized(self) -> None:
        assert Email("  Ada@Example.COM  ").value == "ada@example.com"

    def test_invalid_email_rejected(self) -> None:
        with pytest.raises(ValueError):
            Email("not-an-email")

    def test_email_equality(self) -> None:
        assert Email("a@b.com") == Email("A@B.com")


class TestPhoneNumber:
    def test_valid_phone_accepted(self) -> None:
        assert PhoneNumber("+919876543210").value == "+919876543210"

    def test_invalid_phone_rejected(self) -> None:
        with pytest.raises(ValueError):
            PhoneNumber("123")


class TestFullName:
    def test_valid_name_normalized(self) -> None:
        assert FullName("  Ada  Lovelace ").value == "Ada Lovelace"

    def test_invalid_name_rejected(self) -> None:
        with pytest.raises(ValueError):
            FullName("")

    def test_name_equality(self) -> None:
        assert FullName("Ada Lovelace") == FullName(" Ada   Lovelace ")
