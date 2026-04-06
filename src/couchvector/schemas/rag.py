from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class PromptRequest(BaseModel):
    messages: list[ChatMessage]
    chat_id: UUID | None = None

    # {
    #   "messages": [
    #     { "role": "user", "content": "Why did Ted build you?" },
    #     { "role": "assistant", "content": "So I can fetch his resume faster than his dumbbell progress." },
    #     { "role": "user", "content": "Nice." }
    #   ]
    # }


class ContentChunk(BaseModel):
    slug: str
    title: str
    content: str
    metadata: dict[str, Any] | None = None


class UpdateContentRequest(BaseModel):
    timestamp: str
    content: list[ContentChunk]


class UpdateContentResponse(BaseModel):
    processed: int
    updated: int
    skipped: int
    errors: list[dict[str, str]]
