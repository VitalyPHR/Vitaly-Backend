from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    scope: UUID
    messages: list[Message] = Field(min_length=1, max_length=21)
    context: dict = Field(default_factory=dict)


class ChatResponse(BaseModel):
    request_id: UUID
    answer: str = Field(min_length=1, max_length=8000)
    provider: str
    model: str
    simulated: bool = False
    cached: bool = False
