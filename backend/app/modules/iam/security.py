import re
import secrets
from functools import lru_cache
from hashlib import sha256
from hmac import compare_digest

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=2)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def valid_token(token: str | None) -> str | None:
    return token if token is not None and TOKEN_PATTERN.fullmatch(token) else None


def session_digest(token: str) -> str:
    return sha256(token.encode("ascii")).hexdigest()


def csrf_token(token: str) -> str:
    # Separate from the token digest stored in the database.
    return sha256(b"aiops-csrf-v1\x00" + token.encode("ascii")).hexdigest()


def csrf_matches(token: str, cookie: str | None, header: str | None) -> bool:
    expected = csrf_token(token).encode("ascii")
    return (
        cookie is not None
        and header is not None
        and compare_digest(cookie.encode("utf-8"), expected)
        and compare_digest(header.encode("utf-8"), expected)
    )


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return PASSWORD_HASHER.hash(secrets.token_urlsafe(32))


def verify_password(password: str, encoded: str | None) -> bool:
    """Spend one real verification even for an unknown or disabled user."""
    try:
        return PASSWORD_HASHER.verify(encoded or _dummy_hash(), password) and encoded is not None
    except (VerificationError, InvalidHashError):
        return False
