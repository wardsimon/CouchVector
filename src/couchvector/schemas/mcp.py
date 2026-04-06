from pydantic import BaseModel, Field


class SearchDocumentsInput(BaseModel):
    query: str = Field(min_length=1)
    source_ids: list[str] | None = None
    limit: int = Field(default=10, ge=1, le=50)
    threshold: float = Field(default=0.25, ge=0.0, le=1.0)


class SearchDocumentsResult(BaseModel):
    external_id: str
    source_id: str
    slug: str | None = None
    title: str | None = None
    summary: str | None = None
    similarity: float = Field(ge=0.0, le=1.0)
    canonical_url: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class GetDocumentInput(BaseModel):
    external_id: str = Field(min_length=1)


class DocumentDetail(BaseModel):
    external_id: str
    source_id: str
    slug: str | None = None
    title: str | None = None
    content: str | None = None
    canonical_url: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class SourceSummary(BaseModel):
    source_id: str
    kind: str
    searchable: bool = True
    visible_in_chat: bool = True
    public: bool = False


class ReingestSourceInput(BaseModel):
    source_id: str = Field(min_length=1)
    dry_run: bool = False


class GetRelatedChunksInput(BaseModel):
    external_id: str = Field(min_length=1)
    source_ids: list[str] | None = None
    limit: int = Field(default=8, ge=1, le=50)
    threshold: float = Field(default=0.25, ge=0.0, le=1.0)
