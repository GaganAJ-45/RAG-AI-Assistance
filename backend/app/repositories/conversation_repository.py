"""Persistence queries for private conversations and their messages."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.conversation import Conversation
from ..models.message import Message


class ConversationRepository:
    """Keep every conversation query scoped by workspace and creator."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_owned(
        self, *, workspace_id: int, conversation_id: int, user_id: int
    ) -> Conversation | None:
        return self.session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.workspace_id == workspace_id,
                Conversation.created_by == user_id,
            )
        )

    def list_owned(
        self, *, workspace_id: int, user_id: int, limit: int, offset: int
    ) -> list[tuple[Conversation, int]]:
        statement = (
            select(Conversation, func.count(Message.id))
            .outerjoin(Message, Message.conversation_id == Conversation.id)
            .where(
                Conversation.workspace_id == workspace_id,
                Conversation.created_by == user_id,
            )
            .group_by(Conversation.id)
            .order_by(Conversation.last_message_at.desc(), Conversation.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.execute(statement).all())

    def count_owned(self, *, workspace_id: int, user_id: int) -> int:
        return int(
            self.session.scalar(
                select(func.count(Conversation.id)).where(
                    Conversation.workspace_id == workspace_id,
                    Conversation.created_by == user_id,
                )
            )
            or 0
        )

    def list_messages(
        self, *, conversation_id: int, limit: int, offset: int
    ) -> list[Message]:
        statement = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(statement).all())

    def count_messages(self, *, conversation_id: int) -> int:
        return int(
            self.session.scalar(
                select(func.count(Message.id)).where(
                    Message.conversation_id == conversation_id
                )
            )
            or 0
        )

    def recent_completed_messages(
        self, *, conversation_id: int, limit: int
    ) -> list[Message]:
        statement = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.status == "completed",
                Message.role.in_(("user", "assistant")),
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        return list(reversed(list(self.session.scalars(statement).all())))
