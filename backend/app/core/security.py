"""Security utilities: password hashing, JWT tokens, Fernet credential encryption, RBAC, and target validation."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.database.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)
HOSTNAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9\.\-]{0,252}$")


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _get_fernet() -> Fernet:
    settings = get_settings()
    if settings.NETPULSE_FERNET_KEY:
        try:
            return Fernet(settings.NETPULSE_FERNET_KEY.encode("utf-8"))
        except Exception:
            pass
    # Deterministic fallback derived from NETPULSE_SECRET_KEY so dev/test environments work cleanly
    digest = hashlib.sha256(settings.NETPULSE_SECRET_KEY.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plaintext: Optional[str]) -> Optional[str]:
    if not plaintext:
        return None
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: Optional[str]) -> Optional[str]:
    if not ciphertext:
        return None
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def create_access_token(user_id: int, username: str, role: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.NETPULSE_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.NETPULSE_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        ) from exc


def is_authorized_ip(ip_str: str) -> bool:
    """Ensure target IP falls strictly inside configured authorized networks."""
    settings = get_settings()
    try:
        ip_obj = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False
    return any(ip_obj in cidr for cidr in settings.authorized_cidrs)


def validate_safe_hostname(hostname: str) -> str:
    cleaned = hostname.strip()
    if not cleaned or not HOSTNAME_RE.match(cleaned):
        raise HTTPException(status_code=400, detail="Invalid hostname format")
    return cleaned


def validate_safe_ip(ip_str: str) -> str:
    cleaned = ip_str.strip()
    if not is_authorized_ip(cleaned):
        raise HTTPException(
            status_code=403,
            detail=f"Target IP {cleaned} is outside authorized monitoring networks",
        )
    return cleaned


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import User

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = int(payload["sub"])
    result = await db.execute(select(User).where(User.id == user_id, User.is_active.is_(True)))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def require_roles(*allowed_roles: str):
    async def _role_guard(user=Depends(get_current_user)):
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions; requires one of: {', '.join(allowed_roles)}",
            )
        return user

    return _role_guard


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
