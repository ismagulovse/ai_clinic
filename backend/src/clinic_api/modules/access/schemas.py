"""Public registration input and response owned by the access module."""

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, StrictInt, field_validator, model_validator

_PHONE = re.compile(r"\+?[0-9]{7,15}\Z")
_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+\Z")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")


class RegistrationInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    login: str
    password: str
    full_name: str
    birth_date: date
    phone: str | None = None
    email: str | None = None

    @field_validator("login")
    @classmethod
    def valid_login(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 191:
            raise ValueError("invalid login")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def valid_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 255:
            raise ValueError("invalid full name")
        return cleaned

    @field_validator("password")
    @classmethod
    def nonempty_password(cls, value: str) -> str:
        if not value:
            raise ValueError("password is required")
        return value

    @field_validator("birth_date", mode="before")
    @classmethod
    def strict_iso_date(cls, value: object) -> date:
        if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
            raise ValueError("invalid birth date")
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("invalid birth date") from exc

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = re.sub(r"[\s()-]", "", value)
        if not _PHONE.fullmatch(cleaned):
            raise ValueError("invalid phone")
        return cleaned

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if len(cleaned) > 255 or not _EMAIL.fullmatch(cleaned):
            raise ValueError("invalid email")
        return cleaned

    @model_validator(mode="after")
    def one_contact(self) -> "RegistrationInput":
        if self.phone is None and self.email is None:
            raise ValueError("a contact is required")
        return self

    def validate_for_today(self, today: date) -> None:
        if self.birth_date > today:
            raise ValueError("future birth date")


class RegistrationCreated(BaseModel):
    patient_number: str
    next_step: str = "consents"


class ConsentSigningInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_ids: list[StrictInt]

    @field_validator("document_ids")
    @classmethod
    def exact_distinct_ids(cls, value: list[int]) -> list[int]:
        if (
            len(value) != 3
            or any(type(item) is not int or item <= 0 for item in value)
            or len(set(value)) != 3
        ):
            raise ValueError("three distinct document ids required")
        return value
