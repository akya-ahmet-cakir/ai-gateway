from typing import Literal

from pydantic import BaseModel, Field


class MessageInput(BaseModel):
    id: str | None = None
    content: str = Field(min_length=1, max_length=4_000)
    client_timestamp: str | None = None


class Preferences(BaseModel):
    locale: str = "tr-TR"
    timezone: str = "Europe/Istanbul"
    stream: bool = True


class CreateRunRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    message: MessageInput
    preferences: Preferences = Field(default_factory=Preferences)
    ui_capabilities: list[str] = Field(default_factory=lambda: ["markdown", "alarm_table"])


class CreateRunResponse(BaseModel):
    run_id: str
    conversation_id: str
    status: Literal["queued"] = "queued"
    stream_url: str
    request_id: str


class ErrorBody(BaseModel):
    code: str
    message: str
    retryable: bool
    request_id: str | None = None
    details: dict[str, object] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody
