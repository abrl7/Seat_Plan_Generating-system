"""Password hashing and login tokens."""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Argon2 is slow on purpose, and adds a random salt.

    Slowness makes guessing expensive. The salt gives two people with the same
    password different hashes.
    """
    return _hasher.hash(password)


# Checked when an email doesn't exist, so that case takes as long as a wrong
# password. Otherwise the response time would reveal which emails have accounts.
_NOBODYS_HASH = hash_password(secrets.token_urlsafe())


def password_matches(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _NOBODYS_HASH, password)
    except VerifyMismatchError:
        return False
    return password_hash is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """A fast hash is enough here, because random tokens can't be guessed."""
    return hashlib.sha256(token.encode()).hexdigest()
