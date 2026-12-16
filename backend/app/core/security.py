"""Password hashing and JWT helpers.

Uses bcrypt and PyJWT directly: passlib is unmaintained and breaks with bcrypt>=4.1,
and python-jose has had unpatched CVEs. Both are drop-in for this use.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import bcrypt
import jwt

from app.core.config import get_settings

TokenType = Literal["access", "refresh"]

# Used to keep login timing the same whether or not the email exists.
_DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt(rounds=12)).decode()


class TokenError(Exception):
    pass


@dataclass(frozen=True)
class IssuedToken:
    token: str
    jti: str
    expires_at: datetime
    ttl_seconds: int


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    """Constant-ish time check. Pass hashed=None when the user doesn't exist."""
    try:
        ok = bcrypt.checkpw(password.encode(), (hashed or _DUMMY_HASH).encode())
    except ValueError:
        return False
    return ok and hashed is not None


def _create_token(
    subject: int, token_type: TokenType, ttl: timedelta, extra: dict | None = None
) -> IssuedToken:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + ttl
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(subject),
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": expires_at,
        **(extra or {}),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return IssuedToken(token, jti, expires_at, int(ttl.total_seconds()))


def create_access_token(user_id: int, role: str) -> IssuedToken:
    ttl = timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)
    return _create_token(user_id, "access", ttl, {"role": role})


def create_refresh_token(user_id: int) -> IssuedToken:
    ttl = timedelta(days=get_settings().REFRESH_TOKEN_EXPIRE_DAYS)
    return _create_token(user_id, "refresh", ttl)


def decode_token(token: str, expected_type: TokenType) -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "type", "jti", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError(str(exc)) from exc
    if payload.get("type") != expected_type:
        raise TokenError("Wrong token type")
    if not str(payload["sub"]).isdigit():
        raise TokenError("Invalid subject")
    return payload
