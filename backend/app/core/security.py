"""Password, JWT and cookie security helpers."""

import secrets
from datetime import UTC, datetime, timedelta
from hmac import compare_digest

import jwt
from pwdlib import PasswordHash
from starlette.requests import Request
from starlette.responses import Response

from .config import require_jwt_secret, settings

password_hash = PasswordHash.recommended()
AUTH_COOKIE_NAME = "knowledge_assistant_access"
CSRF_COOKIE_NAME = "knowledge_assistant_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


def hash_password(password: str) -> str:
    """Hash a password with the configured pwdlib Argon2 implementation."""

    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify a password against its stored Argon2 hash."""

    return password_hash.verify(password, hashed_password)


def create_access_token(user_id: int) -> str:
    """Create a short-lived signed JWT containing only the user subject."""

    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "iat": now, "exp": expires_at, "type": "access"}
    return jwt.encode(payload, require_jwt_secret(), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, object]:
    """Decode and validate a signed access token."""

    return jwt.decode(
        token,
        require_jwt_secret(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "iat", "exp"]},
    )


def _secure_cookie() -> bool:
    return settings.environment.lower() == "production"


def set_authentication_cookies(response: Response, token: str) -> None:
    """Set the HttpOnly auth cookie and readable CSRF double-submit cookie."""

    max_age = settings.access_token_expire_minutes * 60
    common = {
        "secure": _secure_cookie(),
        "samesite": settings.cookie_samesite,
        "max_age": max_age,
        "path": "/",
    }
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        **common,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=secrets.token_urlsafe(32),
        httponly=False,
        **common,
    )


def clear_authentication_cookies(response: Response) -> None:
    """Expire both authentication-related cookies."""

    response.delete_cookie(AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def validate_csrf_request(request: Request) -> None:
    """Validate the double-submit token for authenticated state changes."""

    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_token or not header_token or not compare_digest(
        cookie_token, header_token
    ):
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="CSRF validation failed.")
