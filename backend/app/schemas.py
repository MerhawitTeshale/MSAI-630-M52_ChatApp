"""Pydantic schemas for request/response validation."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


# ── Room schemas ─────────────────────────────────────────────────────────────

class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Room name")
    description: str = Field("", max_length=255, description="Optional description")

    @field_validator("name")
    @classmethod
    def name_no_spaces(cls, v: str) -> str:
        return v.strip()


class RoomRead(BaseModel):
    id: int
    name: str
    description: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── User schemas ─────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=50, description="Username")

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        v = v.strip()
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, hyphens, and underscores")
        return v


class UserRead(BaseModel):
    id: int
    username: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Message schemas ───────────────────────────────────────────────────────────

class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000, description="Message content")
    sender: str = Field(..., min_length=1, max_length=50, description="Sender username")


class MessageRead(BaseModel):
    id: int
    content: str
    sender: str
    is_ai: bool
    room_id: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ── WebSocket event schemas ───────────────────────────────────────────────────

class WSMessageIn(BaseModel):
    """Payload sent by a client over WebSocket."""
    content: str = Field(..., min_length=1, max_length=2000)


class WSMessageOut(BaseModel):
    """Payload broadcast to all clients in a room."""
    event: str  # "message" | "join" | "leave" | "ai_response" | "error"
    sender: str
    content: str
    is_ai: bool = False
    message_id: int | None = None
    created_at: str = ""
