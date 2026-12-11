"""Recon security module - password hashing and JWT tokens.

Requires Argon2id for password hashing. No SHA-256 fallback is permitted
in production authentication. If argon2 is unavailable, authentication
must fail safely if the dependency is unavailable.
"""

import base64
import hashlib
import hmac
import json
import secrets
import sys
from datetime import datetime, timedelta, timezone
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import settings

HAS_ARGON2 = True


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return PasswordHasher().hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its Argon2id hash."""
    try:
        PasswordHasher().verify(hashed_password, plain_password)
        return True
    except VerifyMismatchError:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def generate_jwt_token(subject: str, expires_minutes: int | None = None) -> str:
    """Generate a signed (HS256) JWT access token."""
    minutes = (
        expires_minutes
        if expires_minutes is not None
        else settings.access_token_expire_minutes
    )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
        "type": "access",
        "jti": secrets.token_hex(16),
    }

    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()
    signature = hmac.new(
        settings.secret_key.encode(), signing_input, hashlib.sha256
    ).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"


def decode_jwt_token(token: str, secret_key: Optional[str] = None) -> dict:
    """Verify and decode a signed JWT access token."""
    key = (secret_key or settings.secret_key).encode()
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid JWT format")

        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode()
        expected = hmac.new(key, signing_input, hashlib.sha256).digest()
        provided = _b64url_decode(sig_b64)

        if not hmac.compare_digest(expected, provided):
            raise ValueError("Invalid token signature")

        header = json.loads(_b64url_decode(header_b64).decode())
        if header.get("alg") != "HS256":
            raise ValueError("Unsupported token algorithm")

        payload = json.loads(_b64url_decode(payload_b64).decode())
        exp = payload.get("exp")
        if exp is not None and datetime.now(timezone.utc).timestamp() > exp:
            raise ValueError("Token has expired")
        return payload
    except ValueError:
        raise
    except Exception:
        raise ValueError("Invalid or expired token")


def hash_refresh_token(token: str) -> str:
    """Hash a refresh token for secure storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def verify_refresh_token(plain_token: str, stored_hash: str) -> bool:
    """Verify a refresh token against its stored hash."""
    return hmac.compare_digest(hash_refresh_token(plain_token), stored_hash)
