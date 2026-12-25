"""Authentication request and response schemas."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .user import UserResponse


class RegisterRequest(BaseModel):
    """Validated public registration payload."""

    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        """Reject whitespace-only names after normalization."""

        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("Full name is required.")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        """Require a basic mixed-character password strength policy."""

        if not any(character.islower() for character in value):
            raise ValueError("Password must include a lowercase letter.")
        if not any(character.isupper() for character in value):
            raise ValueError("Password must include an uppercase letter.")
        if not any(character.isdigit() for character in value):
            raise ValueError("Password must include a number.")
        return value


class LoginRequest(BaseModel):
    """Validated login payload."""

    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    """Login response without a token or password material."""

    message: str
    user: UserResponse


class MessageResponse(BaseModel):
    """Small success response for logout."""

    message: str
