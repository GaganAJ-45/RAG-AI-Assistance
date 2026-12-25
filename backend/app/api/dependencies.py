"""Reusable FastAPI dependencies for authentication."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..core.security import decode_access_token, validate_csrf_request
from ..database.connection import get_db
from ..models.user import User
from ..repositories.user_repository import UserRepository


def get_current_user(
    request: Request, session: Annotated[Session, Depends(get_db)]
) -> User:
    """Resolve an active user from the HttpOnly authentication cookie."""

    token = request.cookies.get("knowledge_assistant_access")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(token)
        user_id = int(str(payload["sub"]))
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    user = UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_csrf(request: Request) -> None:
    """Require a valid CSRF token for cookie-authenticated mutations."""

    validate_csrf_request(request)
