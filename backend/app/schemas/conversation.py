"""Conversation and persisted message API contracts."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ConversationUpdate(BaseModel):
    """Rename payload for a private conversation."""

    title: str = Field(min_length=1, max_length=200)


class ConversationSummary(BaseModel):
    """Conversation list item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int
    title: str
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime
    message_count: int


class ConversationMessage(BaseModel):
    """Persisted user or assistant message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    sources: list[dict[str, Any]] | None = None
    status: str
    model_name: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    created_at: datetime


class ConversationDetail(BaseModel):
    """Conversation metadata and chronological message page."""

    id: int
    workspace_id: int
    title: str
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime
    total_messages: int
    messages: list[ConversationMessage]


class ConversationListResponse(BaseModel):
    """Paginated private conversation list."""

    total: int
    limit: int
    offset: int
    items: list[ConversationSummary]
