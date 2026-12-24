from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f]+$")]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128, pattern=r"\S")]


class ProfileUpdate(Strict):
    full_name: Name


class Credentials(Strict):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        value = value.strip().lower()
        if len(value) > 254:
            raise ValueError("Email too long")
        return value


class Register(Credentials, ProfileUpdate):
    password: Password


class PasswordChange(Strict):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: str
    is_active: bool
    created_at: datetime


class Login(BaseModel):
    user: Profile
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class Preference(Strict):
    theme: Literal["light", "dark", "system"]
