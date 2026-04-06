from typing import Any

from pydantic import BaseModel, Field


class AnswerQuestionInput(BaseModel):
    question: str = Field(min_length=1)
    source_ids: list[str] | None = None
    limit: int = Field(default=8, ge=1, le=20)
    threshold: float = Field(default=0.25, ge=0.0, le=1.0)


class RetrievedChunk(BaseModel):
    chunk_id: str
    external_id: str
    source_id: str
    slug: str | None = None
    title: str | None = None
    content: str
    similarity: float = Field(ge=0.0, le=1.0)
    canonical_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnswerQuestionOutput(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    used_chunk_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    confidence_note: str | None = None
