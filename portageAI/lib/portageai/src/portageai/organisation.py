import re
from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, EmailStr, Field, field_validator


class Organisation(BaseModel):
    uid: UUID = Field(default_factory=uuid4)
    name: str
    namespace_dsn: str
    users: list[UUID] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)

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
                not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in labels
            )
        ):
            raise ValueError("namespace_dsn must be a valid domain name")
        return value

class User(BaseModel):
    uid: UUID = Field(default_factory=uuid4)
    email: EmailStr
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)