"""Strict staff input and secret-free output."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from clinic_api.modules.access.schemas import RegistrationInput


class StaffInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str
    initial_password: str
    full_name: str
    position: str
    role: Literal["doctor", "admin"]
    specialty: str | None = None

    @field_validator("login")
    @classmethod
    def valid_login(cls, value: str) -> str:
        return RegistrationInput.valid_login(value)

    @field_validator("initial_password")
    @classmethod
    def valid_password(cls, value: str) -> str:
        return RegistrationInput.nonempty_password(value)

    @field_validator("full_name", "position", "specialty")
    @classmethod
    def trimmed(cls, value: str | None, info) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        limit = 255 if info.field_name == "full_name" else 120
        if not cleaned or len(cleaned) > limit:
            raise ValueError("invalid staff field")
        return cleaned

    @model_validator(mode="after")
    def role_fields(self) -> "StaffInput":
        if self.role == "doctor" and self.specialty is None:
            raise ValueError("specialty required")
        if self.role == "admin" and self.specialty is not None:
            raise ValueError("specialty is doctor-only")
        return self


class StaffView(BaseModel):
    user_id: int
    login: str
    role: Literal["doctor", "admin"]
    is_active: bool
    full_name: str
    position: str
    specialty: str | None
