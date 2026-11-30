from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, EmailStr, Field


class User(BaseModel):
    uid: UUID = Field(default_factory=uuid4)
    email: EmailStr
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.now)