"""Settings, read from environment variables or backend/.env."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env")

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "seatplan"
    db_user: str = "seatplan"
    # No default, so the app refuses to start without one.
    # SecretStr hides the value if settings are ever printed or logged.
    db_password: SecretStr = Field(min_length=1)

    # Safe by default. Only a computer without HTTPS should turn this off.
    cookie_secure: bool = True

    @property
    def database_url(self) -> URL:
        # URL.create handles special characters in the password, such as @ or /.
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


settings = Settings()
