"""Settings, read from environment variables or backend/.env."""

from pathlib import Path
from typing import Literal, Self
from zoneinfo import ZoneInfo

from pydantic import EmailStr, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # An empty setting in .env counts as missing.
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True
    )

    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "seatplan"
    db_user: str = "seatplan"
    # No default, so the app refuses to start without one.
    # SecretStr hides the value if settings are ever printed or logged.
    db_password: SecretStr = Field(min_length=1)
    # For a database on another server: "verify-full" encrypts the connection and
    # checks with these trusted certificates that it is the right server.
    db_sslmode: Literal["prefer", "verify-full"] = "prefer"
    db_sslrootcert: str | None = None

    # Safe by default. Only a computer without HTTPS should turn this off.
    cookie_secure: bool = True

    # Exam dates and times are meant in this time zone.
    time_zone: ZoneInfo = ZoneInfo("Asia/Kathmandu")

    # Without a mail server, emails are written to files in backend/outbox.
    email_host: str | None = None
    email_port: int = 587
    email_user: str | None = None
    email_password: SecretStr | None = None
    email_from: EmailStr | None = None
    # With a mail server, all emails go to this address, until sending to students is
    # turned on. So nobody writes to real students by accident.
    email_test_address: EmailStr | None = None
    email_send_to_students: bool = False

    # A public demo: anyone can log in, and all data is deleted every day.
    demo_mode: bool = False

    @model_validator(mode="after")
    def check_demo_settings(self) -> Self:
        if self.demo_mode and self.email_host is not None:
            raise ValueError("A demo must not send emails. Remove EMAIL_HOST.")
        return self

    @model_validator(mode="after")
    def check_email_settings(self) -> Self:
        if self.email_host is None:
            return self
        needed = ["email_user", "email_password", "email_from"]
        if not self.email_send_to_students:
            needed.append("email_test_address")
        missing = [name.upper() for name in needed if getattr(self, name) is None]
        if missing:
            raise ValueError(f"EMAIL_HOST is set, so these are needed too: {missing}")
        return self

    @property
    def email_mode(self) -> Literal["files", "test", "students"]:
        if self.email_host is None:
            return "files"
        return "students" if self.email_send_to_students else "test"

    @property
    def email_target(self) -> str:
        return {
            "files": "files in backend/outbox",
            "test": f"{self.email_test_address} (test)",
            "students": "the students",
        }[self.email_mode]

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
            query=self._ssl_options,
        )

    @property
    def _ssl_options(self) -> dict[str, str]:
        options = {"sslmode": self.db_sslmode}
        if self.db_sslrootcert:
            options["sslrootcert"] = self.db_sslrootcert
        return options


settings = Settings()
