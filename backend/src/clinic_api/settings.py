"""Server-only configuration loaded from environment or a local .env file."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr
    environment: str = "local"


class TestSettings(Settings):
    test_database_url: SecretStr
