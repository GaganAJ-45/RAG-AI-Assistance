"""Persistence operations for users."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.user import User


class UserRepository:
    """Keep user queries separate from authentication policy."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_email(self, email: str) -> User | None:
        """Return a user by its normalized email address."""

        statement = select(User).where(User.email == email)
        return self.session.scalar(statement)

    def get_by_id(self, user_id: int) -> User | None:
        """Return a user by primary key."""

        return self.session.get(User, user_id)

    def add(self, user: User) -> User:
        """Persist and refresh a newly created user."""

        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user
