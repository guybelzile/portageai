import json
from datetime import datetime
from uuid import NAMESPACE_DNS, UUID, uuid4, uuid5

import pytest
from pydantic import ValidationError

from portageai.organisation import Organisation, User


class TestOrganisation:
    def test_uid_is_generated_for_each_instance(self):
        first = Organisation(name="First", namespace_dsn="first.example")
        second = Organisation(name="Second", namespace_dsn="second.example")

        assert isinstance(first.uid, UUID)
        assert isinstance(second.uid, UUID)
        assert first.uid != second.uid

    def test_uid_is_uuid5_of_namespace_dsn(self):
        organisation = Organisation(name="Example", namespace_dsn="example.com")

        assert organisation.uid == uuid5(NAMESPACE_DNS, "example.com")

    def test_explicit_values_are_preserved(self):
        uid = uuid4()
        created_at = datetime(2024, 1, 2, 3, 4, 5)
        users = [
            User(email="first@example.com"),
            User(email="second@example.com"),
        ]

        organisation = Organisation(
            uid=uid,
            name="Example",
            namespace_dsn="example.com",
            users=users,
            created_at=created_at,
        )

        assert organisation.uid == uid
        assert organisation.name == "Example"
        assert organisation.namespace_dsn == "example.com"
        assert [user.email for user in organisation.users] == [
            user.email for user in users
        ]
        assert organisation.created_at == created_at

    def test_default_values_are_set(self):
        before_creation = datetime.now()
        organisation = Organisation(
            name="Example",
            namespace_dsn="example.com",
        )
        after_creation = datetime.now()

        assert isinstance(organisation.uid, UUID)
        assert organisation.users == []
        assert isinstance(organisation.created_at, datetime)
        assert before_creation <= organisation.created_at <= after_creation

    def test_name_is_limited_to_255_characters(self):
        organisation = Organisation(
            name="a" * 255,
            namespace_dsn="example.com",
        )

        assert len(organisation.name) == 255

        with pytest.raises(ValidationError) as exc_info:
            Organisation(
                name="a" * 256,
                namespace_dsn="example.com",
            )

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("name",)

    @pytest.mark.parametrize("field", ["name", "namespace_dsn"])
    def test_required_fields_are_rejected_when_missing(self, field):
        values = {
            "name": "Example",
            "namespace_dsn": "example.com",
        }
        values.pop(field)

        with pytest.raises(ValidationError) as exc_info:
            Organisation(**values)

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == (field,)

    @pytest.mark.parametrize(
        "namespace_dsn",
        [
            "",
            "localhost",
            "-example.com",
            "example-.com",
            "example..com",
            "example_domain.com",
            "example.com/tenant",
            "example.com\n.evil",
        ],
    )
    def test_invalid_namespace_dsn_is_rejected(self, namespace_dsn):
        with pytest.raises(ValidationError) as exc_info:
            Organisation(name="Example", namespace_dsn=namespace_dsn)

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("namespace_dsn",)
        assert exc_info.value.errors()[0]["msg"] == "Value error, namespace_dsn must be a valid domain name"

    def test_namespace_dsn_is_limited_to_253_characters(self):
        namespace_dsn = ("a" * 63) + "." + ("b" * 63) + "." + ("c" * 63) + "." + ("d" * 62)

        with pytest.raises(ValidationError) as exc_info:
            Organisation(name="Example", namespace_dsn=namespace_dsn)

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("namespace_dsn",)

    @pytest.mark.parametrize(
        "namespace_dsn",
        [
            "example.com",
            "sub.example.com",
            "xn--bcher-kva.example",
            "example.com.",
        ],
    )
    def test_valid_namespace_dsn_is_preserved(self, namespace_dsn):
        organisation = Organisation(
            name="Example",
            namespace_dsn=namespace_dsn,
        )

        assert organisation.namespace_dsn == namespace_dsn

    def test_invalid_uid_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            Organisation(
                uid="not-a-uuid",
                name="Example",
                namespace_dsn="example.com",
            )

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("uid",)

    def test_invalid_user_uid_is_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            Organisation(
                name="Example",
                namespace_dsn="example.com",
                users=["not-a-uuid"],
            )

        assert exc_info.value.error_count() == 1
        assert exc_info.value.errors()[0]["loc"] == ("users", 0)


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

    def test_uid_is_deterministic_within_organisation(self):
        first = Organisation.model_validate(
            {
                "name": "Example",
                "namespace_dsn": "example.com",
                "users": [{"email": "user@example.com"}],
            }
        )
        repeated = Organisation.model_validate(
            {
                "name": "Example",
                "namespace_dsn": "example.com",
                "users": [{"email": "user@example.com"}],
            }
        )
        other_organisation = Organisation.model_validate(
            {
                "name": "Other",
                "namespace_dsn": "other.example",
                "users": [{"email": "user@example.com"}],
            }
        )

        assert first.users[0].uid == repeated.users[0].uid
        assert first.users[0].uid != other_organisation.users[0].uid

    def test_uid_is_deterministic_for_user_instances(self):
        organisation = Organisation(
            name="Example",
            namespace_dsn="example.com",
            users=[User(email="user@example.com")],
        )

        assert organisation.users[0].uid == User.uid_for_organisation(
            organisation.uid, "user@example.com"
        )

    def test_explicit_user_uid_is_preserved_in_organisation(self):
        uid = uuid4()
        organisation = Organisation.model_validate(
            {
                "name": "Example",
                "namespace_dsn": "example.com",
                "users": [{"uid": uid, "email": "user@example.com"}],
            }
        )

        assert organisation.users[0].uid == uid


class TestJsonStorage:
    @staticmethod
    def write_config(tmp_path, data_directory):
        config_path = tmp_path / "config.json"
        config_path.write_text(
            json.dumps({"data_directory": data_directory}),
            encoding="utf-8",
        )
        return config_path

    def test_loads_organisations_and_users_from_configured_directory(self, tmp_path):
        data_directory = tmp_path / "organisation-data"
        data_directory.mkdir()
        organisation = Organisation(
            name="Example",
            namespace_dsn="example.com",
            users=[User(email="user@example.com")],
        )
        (data_directory / "example.json").write_text(
            organisation.model_dump_json(),
            encoding="utf-8",
        )
        config_path = self.write_config(tmp_path, "organisation-data")

        organisations = Organisation.load_organisations(config_path)
        users = User.load_users(config_path)

        assert organisations == [organisation]
        assert users == organisation.users
        assert isinstance(organisations[0], Organisation)
        assert isinstance(users[0], User)

    def test_ignores_non_json_files(self, tmp_path):
        data_directory = tmp_path / "organisation-data"
        data_directory.mkdir()
        (data_directory / "notes.txt").write_text("not JSON", encoding="utf-8")
        config_path = self.write_config(tmp_path, "organisation-data")

        assert Organisation.load_organisations(config_path) == []

    def test_missing_data_directory_raises_file_not_found(self, tmp_path):
        config_path = self.write_config(tmp_path, "missing")

        with pytest.raises(FileNotFoundError):
            Organisation.load_organisations(config_path)

    def test_invalid_organisation_json_raises_validation_error(self, tmp_path):
        data_directory = tmp_path / "organisation-data"
        data_directory.mkdir()
        (data_directory / "invalid.json").write_text(
            '{"name": "Invalid", "namespace_dsn": "localhost"}',
            encoding="utf-8",
        )
        config_path = self.write_config(tmp_path, "organisation-data")

        with pytest.raises(ValidationError):
            Organisation.load_organisations(config_path)
