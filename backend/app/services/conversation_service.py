"""Conversation ownership, memory, persistence and chat orchestration."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from ..core.config import settings
from ..models.conversation import Conversation
from ..models.message import Message
from ..rag.generation.rag_pipeline import RAGAnswer, RAGPipeline
from ..rag.retrieval.retrieval_config import validate_query
from ..rag.retrieval.retrieval_service import validate_document_selection
from ..repositories.conversation_repository import ConversationRepository
from .activity_service import record_activity


class ConversationNotFoundError(Exception):
    """Raised without revealing whether a private conversation exists."""


class ConversationValidationError(Exception):
    """Raised for invalid conversation input."""


@dataclass(frozen=True)
class PersistedChatResult:
    """Chat result plus the conversation that now contains the messages."""

    conversation: Conversation
    answer: RAGAnswer


def conversation_title(query: str) -> str:
    """Create a useful title without an extra Gemini request."""

    title = " ".join(query.split()).strip(" ?!.")
    if not title:
        raise ConversationValidationError("A conversation title could not be created.")
    return title[:57].rstrip() + "..." if len(title) > 60 else title


def _history_from_messages(messages: list[Message]) -> list[tuple[str, str]]:
    """Apply character limits while keeping recent messages chronological."""

    bounded: list[tuple[str, str]] = []
    total = 0
    for message in messages:
        remaining = settings.chat_history_max_characters - total
        if remaining <= 0:
            break
        content = message.content[:remaining]
        bounded.append((message.role, content))
        total += len(content)
    return bounded


class ConversationService:
    """Manage private conversation records around the existing RAG pipeline."""

    def __init__(
        self, session: Session, *, pipeline: RAGPipeline | None = None
    ) -> None:
        self.session = session
        self.repository = ConversationRepository(session)
        self.pipeline = pipeline or RAGPipeline()

    def get_owned_or_raise(
        self, *, workspace_id: int, conversation_id: int, user_id: int
    ) -> Conversation:
        conversation = self.repository.get_owned(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user_id,
        )
        if conversation is None:
            raise ConversationNotFoundError
        return conversation

    def list_conversations(
        self, *, workspace_id: int, user_id: int, limit: int, offset: int
    ) -> tuple[int, list[tuple[Conversation, int]]]:
        return (
            self.repository.count_owned(workspace_id=workspace_id, user_id=user_id),
            self.repository.list_owned(
                workspace_id=workspace_id,
                user_id=user_id,
                limit=limit,
                offset=offset,
            ),
        )

    def get_details(
        self,
        *,
        workspace_id: int,
        conversation_id: int,
        user_id: int,
        message_limit: int,
        message_offset: int,
    ) -> tuple[Conversation, int, list[Message]]:
        conversation = self.get_owned_or_raise(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user_id,
        )
        return (
            conversation,
            self.repository.count_messages(conversation_id=conversation.id),
            self.repository.list_messages(
                conversation_id=conversation.id,
                limit=message_limit,
                offset=message_offset,
            ),
        )

    def rename(
        self, *, workspace_id: int, conversation_id: int, user_id: int, title: str
    ) -> Conversation:
        conversation = self.get_owned_or_raise(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user_id,
        )
        clean_title = " ".join(title.split()).strip()
        if not clean_title:
            raise ConversationValidationError("Conversation title cannot be empty.")
        conversation.title = clean_title
        conversation.updated_at = datetime.now(UTC)
        record_activity(
            self.session, actor_user_id=user_id, workspace_id=workspace_id,
            event_type="conversation_updated", entity_type="conversation", entity_id=conversation.id,
            description=f"Renamed conversation {clean_title}.",
        )
        self.session.commit()
        self.session.refresh(conversation)
        return conversation

    def delete(
        self, *, workspace_id: int, conversation_id: int, user_id: int
    ) -> None:
        conversation = self.get_owned_or_raise(
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            user_id=user_id,
        )
        self.session.delete(conversation)
        self.session.commit()
        record_activity(
            self.session, actor_user_id=user_id, workspace_id=workspace_id,
            event_type="conversation_deleted", entity_type="conversation", entity_id=conversation_id,
            description="Deleted a conversation.",
        )
        self.session.commit()

    async def chat(
        self,
        *,
        workspace_id: int,
        user_id: int,
        query: str,
        top_k: int | None,
        document_ids: list[int] | None,
        conversation_id: int | None,
    ) -> PersistedChatResult:
        """Persist the user turn before generation and assistant turn only on success."""

        normalized_query = validate_query(query)
        if document_ids is not None:
            validate_document_selection(
                self.session, workspace_id=workspace_id, document_ids=document_ids
            )

        conversation = None
        created_new = False
        history: list[tuple[str, str]] = []
        if conversation_id is not None:
            conversation = self.get_owned_or_raise(
                workspace_id=workspace_id,
                conversation_id=conversation_id,
                user_id=user_id,
            )
            history = _history_from_messages(
                self.repository.recent_completed_messages(
                    conversation_id=conversation.id,
                    limit=settings.chat_history_max_messages,
                )
            )
        else:
            conversation = Conversation(
                workspace_id=workspace_id,
                created_by=user_id,
                title=conversation_title(normalized_query),
            )
            self.session.add(conversation)
            self.session.flush()
            created_new = True

        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=normalized_query,
            status="completed",
        )
        self.session.add(user_message)
        self.session.commit()
        self.session.refresh(conversation)
        if created_new:
            record_activity(
                self.session, actor_user_id=user_id, workspace_id=workspace_id,
                event_type="conversation_created", entity_type="conversation", entity_id=conversation.id,
                description=f"Started conversation {conversation.title}.",
            )
            self.session.commit()

        try:
            answer = await self.pipeline.answer(
                self.session,
                workspace_id=workspace_id,
                query=normalized_query,
                top_k=top_k,
                document_ids=document_ids,
                history=history,
            )
        except Exception:
            self.session.rollback()
            raise

        assistant_message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=answer.answer,
            sources=[
                {
                    "source_id": source.source_id,
                    "document_id": source.chunk.document_id,
                    "workspace_id": source.chunk.workspace_id,
                    "filename": source.chunk.filename,
                    "file_type": source.chunk.file_type,
                    "page_number": source.chunk.page_number,
                    "chunk_index": source.chunk.chunk_index,
                    "excerpt": source.chunk.text,
                }
                for source in answer.sources
            ],
            status="completed",
            model_name=settings.gemini_llm_model,
        )
        now = datetime.now(UTC)
        conversation.updated_at = now
        conversation.last_message_at = now
        self.session.add(assistant_message)
        record_activity(
            self.session, actor_user_id=user_id, workspace_id=workspace_id,
            event_type="conversation_updated", entity_type="conversation", entity_id=conversation.id,
            description=f"Added a message to {conversation.title}.",
        )
        self.session.commit()
        self.session.refresh(conversation)
        return PersistedChatResult(conversation=conversation, answer=answer)
