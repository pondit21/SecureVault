from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_DATABASE_NAME = "Vault_db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(min_length=1)
    jwt_secret_key: SecretStr = Field(min_length=32)
    expected_database_name: str = Field(
        default=EXPECTED_DATABASE_NAME, min_length=1
    )


def load_settings() -> Settings:
    # BaseSettings reads required fields from environment sources, which mypy
    # cannot represent in the generated constructor signature.
    return Settings()  # type: ignore[call-arg]
