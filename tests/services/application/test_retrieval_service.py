import uuid
from types import SimpleNamespace

from couchvector.schemas.mcp import GetRelatedChunksInput, SearchDocumentsInput
from couchvector.services.application.retrieval import RetrievalService


class FakeSimilarity:
    def __init__(self, value):
        self.value = value

    def label(self, _name):
        return self

    def __ge__(self, _other):
        return self

    def desc(self):
        return self


class FakeDistance:
    def __init__(self, value):
        self.value = value

    def __rsub__(self, other):
        return FakeSimilarity(other - self.value)


class FakeEmbedding:
    def __init__(self):
        self.used_embedding = None

    def cosine_distance(self, embedding):
        self.used_embedding = embedding
        return FakeDistance(0.1)

    def isnot(self, _value):
        return self


class FakeDocModel:
    embedding = FakeEmbedding()


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows
        self.limit_value = None

    def filter(self, _expr):
        return self

    def order_by(self, _expr):
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def all(self):
        if self.limit_value is None:
            return self.rows
        return self.rows[: self.limit_value]


class FakeSession:
    def __init__(self, rows):
        self.rows = rows
        self.last_query = None

    def query(self, *_cols):
        self.last_query = FakeQuery(self.rows)
        return self.last_query


def make_row(
    external_id: str, source: str, similarity: float, content: str = "content"
):
    doc = SimpleNamespace(
        id=uuid.uuid4(),
        document_id=external_id,
        slug=f"{source}/{external_id.replace('.md', '')}",
        title=external_id,
        content=content,
        doc_metadata={"source": source, "summary": f"{source}-summary"},
    )
    return doc, similarity


def test_search_documents_filters_and_dedupes():
    rows = [
        make_row("a.md", "blog", 0.9),
        make_row("a.md", "blog", 0.7),
        make_row("b.md", "kb", 0.8),
    ]
    service = RetrievalService(
        db=FakeSession(rows),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )
    result = service.search_documents(
        SearchDocumentsInput(query="hello", source_ids=["blog"], limit=10)
    )

    assert len(result) == 1
    assert result[0].external_id == "a.md"
    assert result[0].source_id == "blog"


def test_get_related_chunks_excludes_source_document():
    rows = [
        make_row("source.md", "blog", 0.95),
        make_row("other.md", "blog", 0.75),
    ]
    service = RetrievalService(
        db=FakeSession(rows),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )
    result = service.get_related_chunks(
        GetRelatedChunksInput(external_id="source.md", limit=5),
        document_content="seed content",
        document_title="seed title",
    )

    assert len(result) == 1
    assert result[0].external_id == "other.md"


def test_retrieve_chunks_returns_chunk_ids_and_content():
    rows = [
        make_row("a.md", "blog", 0.9, content="body a"),
        make_row("b.md", "kb", 0.8, content="body b"),
    ]
    # Provide explicit chunk ids for deterministic assertions.
    rows[0][0].chunk_id = uuid.uuid4()
    rows[1][0].chunk_id = uuid.uuid4()

    service = RetrievalService(
        db=FakeSession(rows),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )
    chunks = service.retrieve_chunks(
        query="hello", source_ids=None, limit=5, threshold=0.2
    )

    assert len(chunks) == 2
    assert chunks[0].chunk_id
    assert chunks[0].content in {"body a", "body b"}


def test_retrieve_chunks_inferrs_source_from_prefix_without_special_cases():
    row = make_row("guide/intro.md", "ignored", 0.9, content="body")
    row[0].slug = "guide/intro"
    row[0].doc_metadata = {}

    service = RetrievalService(
        db=FakeSession([row]),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )
    chunks = service.retrieve_chunks(
        query="hello", source_ids=None, limit=5, threshold=0.2
    )

    assert chunks[0].source_id == "guide"
    assert chunks[0].canonical_url is None
