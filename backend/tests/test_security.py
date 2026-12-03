from datetime import timedelta

import pytest

from app.core import security


def test_password_hash_and_verification():
    pytest.importorskip("pwdlib")
    raw_password = "Senha-segura-para-teste"
    password_hash = security.hash_password(raw_password)
    assert password_hash != raw_password
    assert security.verify_password(raw_password, password_hash)
    assert not security.verify_password("senha-incorreta", password_hash)


def test_access_token_round_trip(monkeypatch):
    monkeypatch.setattr(security.settings, "secret_key", "x" * 64)
    token = security.create_access_token(42)
    payload = security.decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(security.settings, "secret_key", "x" * 64)
    token = security.create_access_token(42, expires_delta=timedelta(seconds=-1))
    assert security.decode_access_token(token) is None


def test_missing_secret_key_is_rejected(monkeypatch):
    monkeypatch.setattr(security.settings, "secret_key", None)
    assert security.decode_access_token("invalid") is None
