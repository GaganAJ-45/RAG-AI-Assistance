"""Workspace request and response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _clean_text(value: str) -> str:
    return " ".join(value.split())


class WorkspaceCreateRequest(BaseModel):
    """Payload for creating a workspace."""

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = _clean_text(value)
        if not normalized:
            raise ValueError("Workspace name is required.")
        return normalized

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str) -> str:
        return _clean_text(value)


class WorkspaceUpdateRequest(BaseModel):
    """Payload for owner-only workspace updates."""

    name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = _clean_text(value)
        if not normalized:
            raise ValueError("Workspace name cannot be empty.")
        return normalized

    @field_validator("description")
    @classmethod
    def normalize_optional_description(cls, value: str | None) -> str | None:
        return None if value is None else _clean_text(value)


class UserSummary(BaseModel):
    """Safe owner/member information."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr


class WorkspaceResponse(BaseModel):
    """Workspace information visible to an authorized member."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    owner: UserSummary
    current_user_role: Literal["owner", "editor", "viewer"]
    created_at: datetime
    updated_at: datetime
    member_count: int


class WorkspaceListResponse(BaseModel):
    """Paginated workspace listing."""

    items: list[WorkspaceResponse]
    limit: int
    offset: int
    total: int


class WorkspaceMemberResponse(BaseModel):
    """Member information including the effective owner role."""

    user_id: int
    full_name: str
    email: EmailStr
    role: Literal["owner", "editor", "viewer"]
    joined_at: datetime


class WorkspaceDetailResponse(WorkspaceResponse):
    """Workspace details with its authorized member list."""

    members: list[WorkspaceMemberResponse]


class AddMemberRequest(BaseModel):
    """Payload for adding a registered user to a workspace."""

    email: EmailStr
    role: Literal["editor", "viewer"]


class UpdateMemberRequest(BaseModel):
    """Payload for changing an existing member's role."""

    role: Literal["editor", "viewer"]
