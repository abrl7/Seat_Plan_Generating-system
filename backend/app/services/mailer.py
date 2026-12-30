"""Handing one email to a mail server, or writing it to a file.

Two kinds of problems are kept apart. EmailRefused is about one email, such as an
address that doesn't exist. MailerProblem is about our account or connection, so
every other email would fail too.
"""

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from app.config import BACKEND_DIR, Settings
from app.models import Email

OUTBOX = BACKEND_DIR / "outbox"
TIMEOUT = 30  # seconds
SENDER_NAME = "Exam Office"


class EmailRefused(Exception):
    def __init__(self, message: str, *, is_final: bool):
        super().__init__(message)
        self.is_final = is_final  # trying again later won't help


class MailerProblem(Exception):
    pass


def build_message(email: Email, settings: Settings) -> EmailMessage:
    message = EmailMessage()
    message["From"] = formataddr((SENDER_NAME, settings.email_from or "exams@localhost"))
    if settings.email_mode == "test":
        message["To"] = settings.email_test_address
        message["Subject"] = f"[Test for {email.address}] {email.subject}"
    else:
        message["To"] = email.address
        message["Subject"] = email.subject
    # The same ID if we ever send it again, so mail programs can see it is the same.
    domain = (settings.email_from or "exams@localhost").rpartition("@")[2]
    message["Message-ID"] = f"<seat-{email.id}-{email.plan_version or 'admin'}@{domain}>"
    # Tells other mail programs not to answer with an out-of-office email.
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(email.body)
    return message


class FileMailer:
    """For development: no email leaves this computer."""

    def __init__(self, settings: Settings, folder: Path = OUTBOX):
        self.settings = settings
        self.folder = folder

    def send(self, email: Email) -> None:
        self.folder.mkdir(exist_ok=True)
        path = self.folder / f"{email.id}.eml"
        path.write_bytes(build_message(email, self.settings).as_bytes())

    def close(self) -> None:
        pass


class SmtpMailer:
    """Keeps one connection open, because logging in for each email is slow."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.server: smtplib.SMTP | None = None

    def send(self, email: Email) -> None:
        message = build_message(email, self.settings)
        try:
            if self.server is None:
                self.server = self._connect()
            self.server.send_message(message)
        except smtplib.SMTPRecipientsRefused as error:
            [(code, text)] = error.recipients.values()
            self._refuse(code, text)
        except smtplib.SMTPDataError as error:
            self._refuse(error.smtp_code, error.smtp_error)
        except smtplib.SMTPNotSupportedError as error:
            raise EmailRefused(str(error), is_final=True) from error
        except smtplib.SMTPAuthenticationError as error:
            self.close()
            raise MailerProblem(
                "The mail server refused the login. Check EMAIL_USER and EMAIL_PASSWORD."
            ) from error
        except (smtplib.SMTPException, OSError) as error:
            self.close()
            raise MailerProblem(f"The mail server can't be used: {error}") from error

    def close(self) -> None:
        if self.server is not None:
            try:
                self.server.quit()
            except (smtplib.SMTPException, OSError):
                pass  # already closed
            self.server = None

    def _connect(self) -> smtplib.SMTP:
        settings = self.settings
        # This context checks the server's certificate. Without it, smtplib would
        # give our password to any computer that pretends to be the mail server.
        context = ssl.create_default_context()
        address = (settings.email_host, settings.email_port)
        if settings.email_port == 465:
            server = smtplib.SMTP_SSL(*address, timeout=TIMEOUT, context=context)
        else:
            server = smtplib.SMTP(*address, timeout=TIMEOUT)
            server.starttls(context=context)
        server.login(settings.email_user, settings.email_password.get_secret_value())
        return server

    def _refuse(self, code: int, text: bytes) -> None:
        reason = text.decode(errors="replace")
        # Gmail's answer when we reach its daily limit. It arrives as a refusal of one
        # email, but it is about our account.
        if "5.4.5" in reason or "4.4.5" in reason or code == 421:
            self.close()
            raise MailerProblem(f"The mail server stopped accepting emails: {reason}")
        raise EmailRefused(f"{code} {reason}", is_final=code >= 500)


def create_mailer(settings: Settings) -> FileMailer | SmtpMailer:
    return FileMailer(settings) if settings.email_mode == "files" else SmtpMailer(settings)
