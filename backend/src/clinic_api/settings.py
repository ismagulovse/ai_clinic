"""Server-only configuration loaded from environment or a local .env file."""

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


def _database_identity(url: URL) -> tuple[str, int, str | None]:
    host = (url.host or "localhost").casefold()
    if host in {"127.0.0.1", "::1"}:
        host = "localhost"
    return host, url.port or 3306, url.database


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    environment: str = "local"
    clinic_timezone: str = "Europe/Moscow"

    @field_validator("clinic_timezone")
    @classmethod
    def valid_clinic_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("invalid clinic timezone") from exc
        return value


class TestSettings(Settings):
    test_database_url: SecretStr

    @model_validator(mode="after")
    def require_isolated_mysql(self) -> "TestSettings":
        ordinary = make_url(self.database_url.get_secret_value())
        test = make_url(self.test_database_url.get_secret_value())
        if ordinary.drivername != "mysql+pymysql" or test.drivername != "mysql+pymysql":
            raise ValueError("Both database URLs must use mysql+pymysql")
        if not test.database or not test.database.endswith("_test"):
            raise ValueError("TEST_DATABASE_URL must name a *_test database")
        if _database_identity(test) == _database_identity(ordinary):
            raise ValueError("TEST_DATABASE_URL must identify a separate database")
        return self
