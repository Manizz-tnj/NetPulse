"""Security, encryption, RBAC, and input validation tests."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    is_authorized_ip,
    validate_safe_hostname,
    validate_safe_ip,
    verify_password,
)


def test_password_hash_and_verify():
    hashed = hash_password("StrongNetPulse!2026")
    assert hashed != "StrongNetPulse!2026"
    assert verify_password("StrongNetPulse!2026", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_roundtrip_and_invalid():
    token = create_access_token(1, "admin", "admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "1"
    assert payload["username"] == "admin"
    assert payload["role"] == "admin"

    with pytest.raises(HTTPException) as exc:
        decode_access_token("invalid.jwt.token")
    assert exc.value.status_code == 401


def test_fernet_credential_encryption():
    secret = "enterprise_snmp_v3_key_99"
    enc = encrypt_secret(secret)
    assert enc is not None and enc != secret
    assert decrypt_secret(enc) == secret


def test_authorized_ip_and_injection_prevention():
    assert is_authorized_ip("192.168.10.10") is True
    assert is_authorized_ip("127.0.0.1") is True
    assert is_authorized_ip("8.8.8.8") is False
    assert is_authorized_ip("192.168.10.10; rm -rf /") is False

    with pytest.raises(HTTPException):
        validate_safe_ip("8.8.8.8")

    with pytest.raises(HTTPException):
        validate_safe_ip("192.168.10.1 && cat /etc/passwd")

    assert validate_safe_hostname("web.lab.internal") == "web.lab.internal"
    with pytest.raises(HTTPException):
        validate_safe_hostname("web.lab.internal;whoami")
