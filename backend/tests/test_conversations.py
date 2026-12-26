"""Conversation persistence, ownership and memory tests."""

import asyncio

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.conversation import Conversation
from backend.app.models.message import Message
from backend.app.models.user import User
from backend.app.rag.generation.rag_pipeline import RAGAnswer
from backend.app.services.conversation_service import ConversationService
from backend.tests.test_documents import (
    csrf_headers,
    make_workspace,
    register_and_login,
)

pytest_plugins = ("backend.tests.test_documents",)


class FakePipeline:
    def __init__(self) -> None:
        self.histories: list[list[tuple[str, str]]] = []

    async def answer(self, session, **kwargs):
        self.histories.append(kwargs["history"])
        return RAGAnswer(
            answer=f"Answer to {kwargs['query']}",
            status="answered",
            sources=(),
            total_retrieved=1,
        )


class FailingPipeline:
    async def answer(self, session, **kwargs):
        raise RuntimeError("provider failure")


def user_id(session_factory, email: str) -> int:
    with session_factory() as session:
        return session.scalar(select(User.id).where(User.email == email))


def test_chat_creates_persists_and_reuses_private_history(document_context, monkeypatch) -> None:
    owner, _, session_factory, _ = document_context
    register_and_login(owner, "conversation-owner@example.com", "Conversation Owner")
    workspace = make_workspace(owner, "Conversation Workspace")
    pipeline = FakePipeline()
    monkeypatch.setattr(settings, "chat_history_max_messages", 10)
    monkeypatch.setattr(settings, "chat_history_max_characters", 12000)

    with session_factory() as session:
        service = ConversationService(session, pipeline=pipeline)
        first = asyncio.run(
            service.chat(
                workspace_id=workspace["id"],
                user_id=user_id(session_factory, "conversation-owner@example.com"),
                query="What is inheritance in Python?",
                top_k=5,
                document_ids=None,
                conversation_id=None,
            )
        )
        second = asyncio.run(
            service.chat(
                workspace_id=workspace["id"],
                user_id=user_id(session_factory, "conversation-owner@example.com"),
                query="Can you show an example?",
                top_k=5,
                document_ids=None,
                conversation_id=first.conversation.id,
            )
        )

    assert first.conversation.id == second.conversation.id
    assert first.conversation.title == "What is inheritance in Python"
    assert pipeline.histories[0] == []
    assert pipeline.histories[1] == [
        ("user", "What is inheritance in Python?"),
        ("assistant", "Answer to What is inheritance in Python?"),
    ]
    with session_factory() as session:
        messages = session.scalars(
            select(Message)
            .where(Message.conversation_id == first.conversation.id)
            .order_by(Message.id)
        ).all()
        assert [message.role for message in messages] == [
            "user",
            "assistant",
            "user",
            "assistant",
        ]
        assert all(message.status == "completed" for message in messages)


def test_conversation_apis_are_private_and_delete_messages(document_context) -> None:
    owner, member, session_factory, _ = document_context
    register_and_login(owner, "private-owner@example.com", "Private Owner")
    register_and_login(member, "private-member@example.com", "Private Member")
    workspace = make_workspace(owner, "Private Workspace")
    add_member = owner.post(
        f"/api/v1/workspaces/{workspace['id']}/members",
        json={"email": "private-member@example.com", "role": "viewer"},
        headers=csrf_headers(owner),
    )
    assert add_member.status_code == 201

    owner_id = user_id(session_factory, "private-owner@example.com")
    with session_factory() as session:
        conversation = Conversation(
            workspace_id=workspace["id"], created_by=owner_id, title="Private topic"
        )
        session.add(conversation)
        session.flush()
        session.add(
            Message(
                conversation_id=conversation.id,
                role="user",
                content="Private question",
                status="completed",
            )
        )
        session.commit()
        conversation_id = conversation.id

    listing = owner.get(f"/api/v1/workspaces/{workspace['id']}/conversations")
    details = owner.get(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}"
    )
    hidden = member.get(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}"
    )
    renamed = owner.patch(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}",
        json={"title": "Renamed topic"},
        headers=csrf_headers(owner),
    )
    deleted = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}",
        headers=csrf_headers(owner),
    )

    assert listing.status_code == 200
    assert listing.json()["items"][0]["title"] == "Private topic"
    assert details.status_code == 200
    assert details.json()["messages"][0]["content"] == "Private question"
    assert hidden.status_code == 404
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Renamed topic"
    assert deleted.status_code == 204
    with session_factory() as session:
        assert session.get(Conversation, conversation_id) is None
        assert session.scalars(
            select(Message).where(Message.conversation_id == conversation_id)
        ).all() == []


def test_workspace_delete_cascades_conversations_and_messages(document_context) -> None:
    owner, _, session_factory, _ = document_context
    register_and_login(owner, "cascade-owner@example.com", "Cascade Owner")
    workspace = make_workspace(owner, "Cascade Workspace")
    owner_id = user_id(session_factory, "cascade-owner@example.com")
    with session_factory() as session:
        conversation = Conversation(
            workspace_id=workspace["id"], created_by=owner_id, title="To delete"
        )
        session.add(conversation)
        session.flush()
        session.add(
            Message(
                conversation_id=conversation.id,
                role="assistant",
                content="Answer",
                status="completed",
            )
        )
        session.commit()
        conversation_id = conversation.id

    response = owner.delete(
        f"/api/v1/workspaces/{workspace['id']}", headers=csrf_headers(owner)
    )
    assert response.status_code == 204
    with session_factory() as session:
        assert session.get(Conversation, conversation_id) is None
        assert session.scalars(
            select(Message).where(Message.conversation_id == conversation_id)
        ).all() == []


def test_conversation_title_is_bounded_and_empty_titles_rejected(document_context) -> None:
    owner, _, session_factory, _ = document_context
    register_and_login(owner, "title-owner@example.com", "Title Owner")
    workspace = make_workspace(owner, "Title Workspace")
    owner_id = user_id(session_factory, "title-owner@example.com")
    with session_factory() as session:
        conversation = Conversation(
            workspace_id=workspace["id"], created_by=owner_id, title="Original"
        )
        session.add(conversation)
        session.commit()
        conversation_id = conversation.id

    too_long = owner.patch(
        f"/api/v1/workspaces/{workspace['id']}/conversations/{conversation_id}",
        json={"title": "   "},
        headers=csrf_headers(owner),
    )
    assert too_long.status_code == 422


def test_failed_generation_keeps_user_turn_without_false_assistant(
    document_context,
) -> None:
    owner, _, session_factory, _ = document_context
    register_and_login(owner, "failure-owner@example.com", "Failure Owner")
    workspace = make_workspace(owner, "Failure Workspace")
    owner_id = user_id(session_factory, "failure-owner@example.com")
    with session_factory() as session:
        service = ConversationService(session, pipeline=FailingPipeline())
        with pytest.raises(RuntimeError):
            asyncio.run(
                service.chat(
                    workspace_id=workspace["id"],
                    user_id=owner_id,
                    query="A question that fails",
                    top_k=5,
                    document_ids=None,
                    conversation_id=None,
                )
            )
        messages = session.scalars(select(Message)).all()
        assert [message.role for message in messages] == ["user"]


def test_memory_limits_keep_recent_messages_chronological(document_context, monkeypatch) -> None:
    owner, _, session_factory, _ = document_context
    register_and_login(owner, "memory-owner@example.com", "Memory Owner")
    workspace = make_workspace(owner, "Memory Workspace")
    owner_id = user_id(session_factory, "memory-owner@example.com")
    with session_factory() as session:
        conversation = Conversation(
            workspace_id=workspace["id"], created_by=owner_id, title="Memory"
        )
        session.add(conversation)
        session.flush()
        session.add_all(
            [
                Message(
                    conversation_id=conversation.id,
                    role="user",
                    content="one",
                    status="completed",
                ),
                Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content="two",
                    status="completed",
                ),
                Message(
                    conversation_id=conversation.id,
                    role="user",
                    content="three",
                    status="completed",
                ),
            ]
        )
        session.commit()
        conversation_id = conversation.id
        pipeline = FakePipeline()
        monkeypatch.setattr(settings, "chat_history_max_messages", 2)
        monkeypatch.setattr(settings, "chat_history_max_characters", 5)
        asyncio.run(
            ConversationService(session, pipeline=pipeline).chat(
                workspace_id=workspace["id"],
                user_id=owner_id,
                query="four",
                top_k=5,
                document_ids=None,
                conversation_id=conversation_id,
            )
        )

    assert pipeline.histories[0] == [("assistant", "two"), ("user", "th")]
