from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt import InvalidTokenError

from app.core.config import settings


def hash_password(password: str) -> str:
    from pwdlib import PasswordHash

    return PasswordHash.recommended().hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    from pwdlib import PasswordHash

    try:
        return PasswordHash.recommended().verify(password, password_hash)
    except Exception:
        return False


def _secret_key() -> str:
    secret = settings.secret_key
    if not secret or len(secret) < 32:
        raise RuntimeError("SECRET_KEY não configurada ou menor que 32 caracteres.")
    return secret


def validate_security_configuration() -> None:
    _secret_key()


def create_access_token(subject: str | int, expires_delta: timedelta | None = None) -> str:
    now = datetime.now(UTC)
    expires_at = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload = {"sub": str(subject), "iat": now, "exp": expires_at}
    return jwt.encode(payload, _secret_key(), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(
            token,
            _secret_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "iat", "exp"]},
        )
    except (InvalidTokenError, RuntimeError, TypeError, ValueError):
        return None