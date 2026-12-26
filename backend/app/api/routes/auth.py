"""Registration, login, current-user and logout endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ...core.config import settings
from ...core.rate_limit import enforce_rate_limit
from ...core.security import clear_authentication_cookies, create_access_token
from ...database.connection import get_db
from ...models.user import User
from ...schemas.auth import (
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RegisterRequest,
)
from ...schemas.user import UserResponse
from ...services.auth_service import (
    AuthenticationError,
    UserAlreadyExistsError,
    authenticate_user,
    register_user,
)
from ..dependencies import get_current_user, require_csrf

router = APIRouter(prefix="/auth", tags=["authentication"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CsrfCheck = Annotated[None, Depends(require_csrf)]


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a normal user",
)
def register(payload: RegisterRequest, session: DatabaseSession, request: Request) -> User:
    """Register a user; public registration can never select the admin role."""

    enforce_rate_limit(
        request, bucket="register", limit=settings.registration_rate_limit_per_window
    )
    try:
        return register_user(
            session,
            full_name=payload.full_name,
            email=str(payload.email),
            password=payload.password,
        )
    except UserAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with that email already exists.",
        ) from None


@router.post("/login", response_model=LoginResponse, summary="Log in")
def login(
    payload: LoginRequest,
    response: Response,
    session: DatabaseSession,
    request: Request,
) -> LoginResponse:
    """Verify credentials and issue an HttpOnly JWT cookie."""

    enforce_rate_limit(request, bucket="login", limit=settings.auth_rate_limit_per_window)
    try:
        user = authenticate_user(
            session,
            email=str(payload.email),
            password=payload.password,
        )
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    response_token = create_access_token(user.id)
    from ...core.security import set_authentication_cookies

    set_authentication_cookies(response, response_token)
    return LoginResponse(message="Login successful.", user=user)


@router.get("/me", response_model=UserResponse, summary="Get the current user")
def current_user(user: CurrentUser) -> User:
    """Return the active user represented by the authentication cookie."""

    return user


@router.post("/logout", response_model=MessageResponse, summary="Log out")
def logout(
    response: Response,
    _csrf: CsrfCheck,
    _user: CurrentUser,
) -> MessageResponse:
    """Validate CSRF, then clear the auth and CSRF cookies."""

    clear_authentication_cookies(response)
    return MessageResponse(message="Logout successful.")
