from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt import InvalidTokenError

from app.core.config import settings


# armazenamos apenas o hash da senha; o algoritmo e seus parâmetros ficam a cargo da configuração recomendada pelo pwdlib.
def hash_password(password: str) -> str:
    from pwdlib import PasswordHash

    return PasswordHash.recommended().hash(password)


# valida a senha sem devolver detalhes internos em caso de hash inválido ou incompatível.
def verify_password(password: str, password_hash: str) -> bool:
    from pwdlib import PasswordHash

    try:
        return PasswordHash.recommended().verify(password, password_hash)
    except Exception:
        return False


# centraliza a validação da chave usada para assinar tokens, recusando configurações ausentes ou curtas demais.
def _secret_key() -> str:
    secret = settings.secret_key
    if not secret or len(secret) < 32:
        raise RuntimeError("SECRET_KEY não configurada ou menor que 32 caracteres.")
    return secret


# permite verificar a configuração de autenticação durante a inicialização, antes de emitir ou validar tokens.
def validate_security_configuration() -> None:
    _secret_key()


# emite um JWT com identificador do usuário e tempos de emissão/expiração para reconhecer sessões nas rotas protegidas.
def create_access_token(subject: str | int, expires_delta: timedelta | None = None) -> str:
    now = datetime.now(UTC)
    expires_at = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload = {"sub": str(subject), "iat": now, "exp": expires_at}
    return jwt.encode(payload, _secret_key(), algorithm=settings.jwt_algorithm)


# aceita somente tokens válidos para o algoritmo configurado e com os campos obrigatórios; tokens inválidos retornam ausência de payload.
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