from textwrap import dedent

from llama_index.core.base.embeddings.base import BaseEmbedding

from couchvector.models.doc import Doc
from couchvector.services.docs_ingester import (
    chunk_text,
    ingest_all,
    ingest_doc,
    normalize_heading,
)
from couchvector.settings import settings
from tests.conftest import FakeCouchDB, FakeQuery
from tests.conftest import FakeSession as BaseSession


class FakeEmbed(BaseEmbedding):
    """Minimal embedder to avoid external calls in tests."""

    model_name: str = "fake"

    def _get_query_embedding(self, _text: str):
        return [0.0, 0.0]

    async def _aget_query_embedding(self, _text: str):
        return [0.0, 0.0]

    def _get_text_embedding(self, _text: str):
        return [0.0, 0.0]


class IngestFakeQuery(FakeQuery):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.deleted = False
        self.delete_kwargs = None

    def delete(self, synchronize_session=None):
        self.deleted = True
        self.delete_kwargs = {"synchronize_session": synchronize_session}


class IngestFakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.queries = []
        self.commit_calls = 0

    def query(self, *cols):
        self.queried_model = cols[0] if cols else None
        query = IngestFakeQuery(self.rows, first_result=self.first_result)
        self.last_query = query
        self.queries.append(query)
        return query

    def add_all(self, objs):
        self.added.extend(objs)

    def commit(self):
        self.commit_calls += 1
        self.committed = True


def fake_chunk_text(text, *_args, **_kwargs):
    """Return the full text as a single chunk to avoid networked splitters."""
    return [text] if text else []


def test_ingest_doc_returns_none_when_parse_fails():
    db = IngestFakeSession()
    raw_doc = {"_id": "notes/empty.md", "path": "notes/empty.md"}

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        parse_document_data_fn=lambda *args, **kwargs: None,
        chunk_text_fn=fake_chunk_text,
    )

    assert result is None
    assert db.added == []
    assert db.commit_calls == 0
    assert db.queries == []


def test_ingest_doc_returns_none_when_content_missing():
    db = IngestFakeSession()
    raw_doc = {"_id": "notes/no-content.md", "path": "notes/no-content.md"}

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        parse_document_data_fn=lambda *args, **kwargs: {
            "slug": "notes/no-content",
            "title": "No Content",
            "content": None,
        },
        chunk_text_fn=fake_chunk_text,
    )

    assert result is None
    assert db.added == []
    assert db.commit_calls == 0
    assert db.queries == []


def test_ingest_doc_ingests_and_replaces_existing():
    db = IngestFakeSession()
    raw_doc = {"_id": "doc-123", "path": "notes/hello.md"}

    def fake_parse(raw, slug, include_content, parser):
        return {
            "content": "Alpha Bravo",
            "slug": "notes/hello",
            "title": "Hello Title",
            "tags": ["tech"],
            "summary": "Summary text",
            "publishedAt": "2024-01-01",
            "updatedAt": "2024-02-01",
        }

    calls = []

    def fake_enhance_content(*, content, title, metadata):
        calls.append({"content": content, "title": title, "metadata": metadata})
        return f"enhanced:{title}:{content}"

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        enhance_content=fake_enhance_content,
        embed_text_fn=lambda text: [0.1, 0.2, 0.3],
        parse_document_data_fn=fake_parse,
        chunk_text_fn=fake_chunk_text,
    )

    assert result == "notes/hello"
    assert len(db.added) == 1
    stored = db.added[0]
    assert isinstance(stored, Doc)
    assert stored.document_id == "doc-123"
    assert stored.slug == "notes/hello"
    assert stored.title == "Hello Title"
    assert stored.content == "Alpha Bravo"
    assert stored.embedding == [0.1, 0.2, 0.3]
    assert stored.doc_metadata["source"] == "notes"
    assert stored.doc_metadata["tags"] == ["tech"]
    assert db.queries[0].filtered is not None
    assert db.queries[0].delete_kwargs == {"synchronize_session": False}
    assert db.committed is True
    assert calls[0]["metadata"]["summary"] == "Summary text"


def test_ingest_doc_sets_section_and_order_metadata():
    db = IngestFakeSession()
    raw_doc = {"_id": "doc-sections", "path": "notes/sections.md"}

    content = dedent(
        """
        # Title 😎
        ## Section One 🚀
        Alpha line
        ## Section Two 🧠
        Bravo line
        """
    ).strip()

    def parse_fn(*_args, **_kwargs):
        return {
            "content": content,
            "slug": "notes/sections",
            "title": "Doc With Sections",
        }

    def chunk_text_fn(*_args, **_kwargs):
        return ["Alpha line", "Bravo line"]

    ingest_doc(
        db,
        raw_doc,
        parser=object(),
        parse_document_data_fn=parse_fn,
        chunk_text_fn=chunk_text_fn,
        enhance_content=lambda **kwargs: kwargs["content"],
        embed_text_fn=lambda _text: [0.0, 0.0],
    )

    assert len(db.added) == 2
    first, second = db.added

    assert first.doc_metadata["order"] == 0
    assert first.doc_metadata["section"] == "Section One"
    assert first.doc_metadata["heading_path"] == ["Title", "Section One"]

    assert second.doc_metadata["order"] == 1
    assert second.doc_metadata["section"] == "Section Two"
    assert second.doc_metadata["heading_path"] == ["Title", "Section Two"]


def test_normalize_heading_strips_bmp_emojis_and_joiners():
    raw = "⚡️ Fast Path \ufe0f\u200d\u2642\ufe0f"
    assert normalize_heading(raw) == "Fast Path"


def test_ingest_doc_sets_source_and_metadata_fields():
    db = IngestFakeSession()
    raw_doc = {"_id": "guide-1", "path": "guides/note.md"}

    def parse_fn(raw, slug, include_content, parser):
        return {
            "content": "Guide content",
            "slug": "guides/note",
            "title": "Guide Note",
            "tags": ["guide"],
            "summary": "guide summary",
            "publishedAt": "2024-03-01",
            "updatedAt": "2024-03-02",
        }

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        parse_document_data_fn=parse_fn,
        chunk_text_fn=lambda *args, **kwargs: ["guide chunk"],
        enhance_content=lambda **kwargs: kwargs["content"],
        embed_text_fn=lambda _text: [9, 9],
    )

    assert result == "guides/note"
    stored = db.added[0]
    assert stored.doc_metadata["source"] == "guides"
    assert stored.doc_metadata["created_at"] == "2024-03-01"
    assert stored.doc_metadata["updated_at"] == "2024-03-02"
    assert stored.doc_metadata["summary"] == "guide summary"


def test_ingest_doc_uses_id_when_path_missing():
    db = IngestFakeSession()
    raw_doc = {"_id": "notes/no-path.md"}

    def parse_fn(raw, slug, include_content, parser):
        # slug should come from _id fallback
        return {
            "content": "text",
            "slug": slug,
            "title": "No Path",
        }

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        parse_document_data_fn=parse_fn,
        chunk_text_fn=lambda *args, **kwargs: ["chunk"],
        enhance_content=lambda **kwargs: kwargs["content"],
        embed_text_fn=lambda _text: [1, 2, 3],
    )

    assert result == raw_doc["_id"]
    assert db.added[0].slug == raw_doc["_id"]


def test_ingest_doc_skips_failed_chunks_but_commits_success():
    db = IngestFakeSession()
    raw_doc = {"_id": "doc-456", "path": "notes/mixed.md"}

    def parse_fn(*args, **kwargs):
        return {
            "content": "content that will be chunked",
            "slug": "notes/mixed",
            "title": "Mixed Case",
            "tags": [],
            "summary": None,
        }

    def chunker(*_args, **_kwargs):
        return ["ok", "boom"]

    def embed_text_fn(text):
        if text == "boom":
            raise RuntimeError("fail embed")
        return ["vec"]

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        enhance_content=lambda **kwargs: kwargs["content"],
        embed_text_fn=embed_text_fn,
        parse_document_data_fn=parse_fn,
        chunk_text_fn=chunker,
    )

    assert result == "notes/mixed"
    assert len(db.added) == 1
    assert db.added[0].content == "ok"
    assert db.committed is True
    assert db.queries[0].delete_kwargs == {"synchronize_session": False}


def test_ingest_doc_returns_none_when_all_chunks_fail():
    db = IngestFakeSession()
    raw_doc = {"_id": "doc-789", "path": "notes/fail.md"}

    def parse_fn(*args, **kwargs):
        return {
            "content": "anything",
            "slug": "notes/fail",
            "title": "Fail Title",
        }

    def chunker(*_args, **_kwargs):
        return ["bad"]

    def embed_fail(_content):
        raise RuntimeError("nope")

    result = ingest_doc(
        db,
        raw_doc,
        parser=object(),
        enhance_content=lambda **kwargs: kwargs["content"],
        embed_text_fn=embed_fail,
        parse_document_data_fn=parse_fn,
        chunk_text_fn=chunker,
    )

    assert result is None
    assert db.added == []
    assert db.commit_calls == 0
    assert db.queries == []


def test_ingest_all_filters_docs_and_calls_ingest():
    docs = {
        "keep-notes": {
            "_id": "notes/keep.md",
            "path": "notes/keep.md",
            "type": "plain",
        },
        "keep-guides": {
            "_id": "guides/keep.md",
            "path": "guides/keep.md",
            "type": "plain",
        },
        "skip-type": {
            "_id": "notes/skip.md",
            "path": "notes/skip.md",
            "type": "binary",
        },
        "keep-id-only": {
            "_id": "reference/id-only.md",
            "type": "plain",
        },
    }
    parser = type("Parser", (), {"db": FakeCouchDB(docs)})()

    ingested = []

    def ingest_fn(db, doc, parser):
        ingested.append(doc["_id"])

    ingest_all(IngestFakeSession(), parser=parser, ingest_fn=ingest_fn)

    assert ingested == ["notes/keep.md", "guides/keep.md", "reference/id-only.md"]


def test_ingest_all_deletes_marked_docs():
    docs = {
        "gone": {"_id": "notes/gone.md", "deleted": True, "type": "plain"},
    }
    parser = type("Parser", (), {"db": FakeCouchDB(docs)})()
    db = IngestFakeSession()

    ingest_all(db, parser=parser)

    assert len(db.queries) == 1
    assert db.queries[0].deleted is True
    assert db.committed is True


def test_chunk_text():
    text = "one two three four five six"
    result = chunk_text(text, embed_model=FakeEmbed())

    assert isinstance(result, list)
    assert all(isinstance(chunk, str) and chunk for chunk in result)


def test_chunk_text_handles_empty_string():
    assert chunk_text("", embed_model=FakeEmbed()) == []


def test_chunk_text_uses_openai_base_url(monkeypatch):
    captured: dict[str, object] = {}

    class FakeEmbeddingModel:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    class FakeNode:
        def get_content(self):
            return "chunk"

    class FakeSplitter:
        def __init__(self, *, embed_model):
            self.embed_model = embed_model

        def get_nodes_from_documents(self, _documents):
            return [FakeNode()]

    monkeypatch.setattr(
        "couchvector.services.docs_ingester.OpenAIEmbedding",
        FakeEmbeddingModel,
    )
    monkeypatch.setattr(
        "couchvector.services.docs_ingester.SemanticSplitterNodeParser",
        FakeSplitter,
    )
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "token")
    monkeypatch.setattr(
        settings,
        "OPENAI_BASE_URL",
        "https://llm.example.com/v1",
    )

    assert chunk_text("hello") == ["chunk"]
    assert captured["api_key"] == "token"
    assert captured["api_base"] == "https://llm.example.com/v1"
