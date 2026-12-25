"""Registration and credential verification business logic."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core.security import hash_password, verify_password
from ..models.user import User
from ..repositories.user_repository import UserRepository


class UserAlreadyExistsError(Exception):
    """Raised when registration conflicts with an existing email."""


class AuthenticationError(Exception):
    """Raised for invalid credentials or inactive accounts."""


def normalize_email(email: str) -> str:
    """Normalize email identity consistently before persistence and lookup."""

    return email.strip().lower()


def register_user(
    session: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> User:
    """Create a normal user with an Argon2 password hash."""

    repository = UserRepository(session)
    normalized_email = normalize_email(email)
    if repository.get_by_email(normalized_email) is not None:
        raise UserAlreadyExistsError

    user = User(
        full_name=full_name,
        email=normalized_email,
        hashed_password=hash_password(password),
        role="user",
        is_active=True,
    )
    try:
        return repository.add(user)
    except IntegrityError as exc:
        session.rollback()
        raise UserAlreadyExistsError from exc


def authenticate_user(session: Session, *, email: str, password: str) -> User:
    """Verify credentials without disclosing whether an email exists."""

    user = UserRepository(session).get_by_email(normalize_email(email))
    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError
    if not user.is_active:
        raise AuthenticationError
    return user
