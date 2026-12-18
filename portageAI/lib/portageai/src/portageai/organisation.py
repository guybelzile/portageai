import re
from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_DNS, UUID, uuid4, uuid5

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)


class JsonStorageConfig(BaseModel):
    data_directory: Path


def _configured_data_directory(config_file: str | Path) -> Path:
    config_path = Path(config_file)
    config = JsonStorageConfig.model_validate_json(
        config_path.read_text(encoding="utf-8")
    )
    data_directory = config.data_directory
    if not data_directory.is_absolute():
        data_directory = config_path.parent / data_directory

    if not data_directory.is_dir():
        if data_directory.exists():
            raise NotADirectoryError(data_directory)
        raise FileNotFoundError(data_directory)
    return data_directory


def _write_json(model: BaseModel, file_path: str | Path) -> None:
    Path(file_path).write_text(model.model_dump_json(indent=2), encoding="utf-8")


class User(BaseModel):
    uid: UUID = Field(
        default_factory=uuid4,
        description="Unique identifier for the organisation; generated from namespace_dsn if provided, otherwise randomly.",
    )
    email: EmailStr
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)

    @staticmethod
    def uid_for_organisation(namespace: UUID, email: EmailStr | str) -> UUID:
        return uuid5(namespace, str(email))

    @classmethod
    def load_users(cls, config_file: str | Path) -> list["User"]:
        return [
            user
            for organisation in Organisation.load_organisations(config_file)
            for user in organisation.users
        ]

    def write_json(self, file_path: str | Path) -> None:
        _write_json(self, file_path)


class Organisation(BaseModel):
    uid: UUID = Field(
        default_factory=uuid4,
        description="Unique identifier for the organisation; generated from namespace_dsn if provided, otherwise randomly.",
    )
    name: str = Field(max_length=255)
    namespace_dsn: str = Field(max_length=253)
    users: list[User] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)

    @classmethod
    def load_organisations(cls, config_file: str | Path) -> list["Organisation"]:
        data_directory = _configured_data_directory(config_file)
        return [
            cls.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted(data_directory.glob("*.json"))
        ]

    def write_json(self, file_path: str | Path) -> None:
        _write_json(self, file_path)

    @model_validator(mode="before")
    @classmethod
    def generate_uid(cls, value: object) -> object:
        if (
            isinstance(value, dict)
            and "uid" not in value
            and isinstance(value.get("namespace_dsn"), str)
        ):
            return {
                **value,
                "uid": uuid5(NAMESPACE_DNS, value["namespace_dsn"]),
            }
        return value

    @field_validator("users", mode="before")
    @classmethod
    def generate_user_uids(cls, value: object, info: ValidationInfo) -> object:
        namespace = info.data.get("uid")
        if not isinstance(namespace, UUID) or not isinstance(value, list):
            return value

        users = []
        for user in value:
            if isinstance(user, User) and "uid" not in user.model_fields_set:
                user = user.model_copy(
                    update={"uid": User.uid_for_organisation(namespace, user.email)}
                )
            elif isinstance(user, dict) and "uid" not in user and "email" in user:
                user = {
                    **user,
                    "uid": User.uid_for_organisation(namespace, user["email"]),
                }
            users.append(user)
        return users

    @field_validator("namespace_dsn")
    def validate_namespace_dsn(cls, value: str) -> str:
        domain = value.removesuffix(".")
        try:
            domain = domain.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise ValueError("namespace_dsn must be a valid domain name") from exc

        labels = domain.split(".")
        if (
            len(labels) < 2
            or len(domain) > 253
            or any(
                not re.fullmatch(
                    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label
                )
                for label in labels
            )
        ):
            raise ValueError("namespace_dsn must be a valid domain name")
        return value
