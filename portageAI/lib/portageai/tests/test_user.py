from datetime import datetime
from uuid import UUID, uuid4

import pytest
from portageai.user import User
from pydantic import ValidationError


class TestUser:
    def test_uid_is_generated_for_each_instance(self):
        first_user = User(email="first@example.com")
        second_user = User(email="second@example.com")

        assert isinstance(first_user.uid, UUID)
        assert isinstance(second_user.uid, UUID)
        assert first_user.uid != second_user.uid

    def test_explicit_values_are_preserved(self):
        uid = uuid4()
        created_at = datetime(2024, 1, 2, 3, 4, 5)

        user = User(
            uid=uid,
            email="user@example.com",
            is_active=False,
            created_at=created_at,
        )

        assert user.uid == uid
        assert str(user.email) == "user@example.com"
        assert user.is_active is False
        assert user.created_at == created_at

    def test_default_values_are_set(self):
        before_creation = datetime.now()
        user = User(email="user@example.com")
        after_creation = datetime.now()

        assert isinstance(user.uid, UUID)
        assert user.is_active is True
        assert isinstance(user.created_at, datetime)
        assert before_creation <= user.created_at <= after_creation

    def test_email_is_required(self):
        with pytest.raises(ValidationError) as exc_info:
            User()

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("email",)

    def test_invalid_email_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            User(email="not-an-email")

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("email",)

    def test_invalid_uid_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            User(email="user@example.com", uid="not-a-uuid")

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("uid",)
