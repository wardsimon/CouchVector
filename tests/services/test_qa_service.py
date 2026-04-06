import json
import uuid
from types import SimpleNamespace

import pytest

from couchvector.schemas.qa import AnswerQuestionInput, RetrievedChunk
from couchvector.services.qa_service import QAService


class FakeSimilarity:
    def __init__(self, value):
        self.value = value
        self.label_name = None
        self.ge_other = None

    def label(self, name):
        self.label_name = name
        return self

    def __ge__(self, other):
        self.ge_other = other
        return ("ge", self.value, other)

    def desc(self):
        return f"desc({self.value})"


class FakeDistance:
    def __init__(self, value):
        self.value = value

    def __rsub__(self, other):
        return FakeSimilarity(other - self.value)


class FakeEmbedding:
    def __init__(self, distance_value=0.1):
        self.distance_value = distance_value
        self.used_embedding = None
        self.isnot_arg = None

    def cosine_distance(self, embedding):
        self.used_embedding = embedding
        return FakeDistance(self.distance_value)

    def isnot(self, value):
        self.isnot_arg = value
        return ("isnot", value)


class FakeOp:
    def __init__(self, name, arg):
        self.name = name
        self.arg = arg

    def in_(self, values):
        return (self.name, self.arg, "in", tuple(values))


class FakeColumn:
    def op(self, operator):
        return lambda arg: FakeOp(operator, arg)


class FakeDocModel:
    embedding = FakeEmbedding()
    doc_metadata = FakeColumn()


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows
        self.filters = []
        self.order_expr = None
        self.limit_value = None

    def filter(self, expr):
        self.filters.append(expr)
        return self

    def order_by(self, expr):
        self.order_expr = expr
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


class FakeCompletions:
    def __init__(self, response_content: str):
        self.response_content = response_content
        self.kwargs = None
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        self.kwargs = kwargs
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=self.response_content))
            ]
        )


class FakeRetrievalService:
    def __init__(self, chunks):
        self.chunks = chunks
        self.calls = []

    def retrieve_chunks(
        self, *, query, source_ids, limit, threshold, candidate_limit=None
    ):
        self.calls.append(
            {
                "query": query,
                "source_ids": source_ids,
                "limit": limit,
                "threshold": threshold,
                "candidate_limit": candidate_limit,
            }
        )
        return self.chunks


def make_doc(
    *,
    external_id: str,
    slug: str,
    title: str,
    content: str,
    source: str,
    similarity: float,
):
    doc = SimpleNamespace(
        id=uuid.uuid4(),
        chunk_id=uuid.uuid4(),
        document_id=external_id,
        slug=slug,
        title=title,
        content=content,
        doc_metadata={"source": source, "tags": [source]},
    )
    return doc, similarity


def test_retrieve_chunks_filters_sources_and_deduplicates():
    blog_high = make_doc(
        external_id="blog/alpha.md",
        slug="blog/alpha",
        title="Alpha",
        content="same body",
        source="blog",
        similarity=0.91,
    )
    blog_low = make_doc(
        external_id="blog/alpha.md",
        slug="blog/alpha",
        title="Alpha",
        content="same body",
        source="blog",
        similarity=0.62,
    )
    kb_row = make_doc(
        external_id="kb/bravo.md",
        slug="kb/bravo",
        title="Bravo",
        content="knowledge body",
        source="kb",
        similarity=0.77,
    )
    session = FakeSession(rows=[kb_row, blog_low, blog_high])

    service = QAService(
        db=session,
        ai_client=SimpleNamespace(),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )
    chunks = service.retrieve_chunks(
        AnswerQuestionInput(question="Where is alpha?", source_ids=["blog"], limit=5)
    )

    assert len(chunks) == 1
    assert chunks[0].source_id == "blog"
    assert chunks[0].similarity == 0.91
    assert session.last_query.limit_value == 15
    assert FakeDocModel.embedding.used_embedding == [0.0] * 1536


def test_build_grounded_context_respects_character_limit():
    chunk_1 = RetrievedChunk(
        chunk_id="chunk-1",
        external_id="blog/a.md",
        source_id="blog",
        slug="blog/a",
        title="A",
        content="A" * 500,
        similarity=0.8,
    )
    chunk_2 = RetrievedChunk(
        chunk_id="chunk-2",
        external_id="blog/b.md",
        source_id="blog",
        slug="blog/b",
        title="B",
        content="B" * 500,
        similarity=0.7,
    )
    service = QAService(
        db=FakeSession([]),
        ai_client=SimpleNamespace(),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
        context_char_limit=600,
    )

    context = service.build_grounded_context([chunk_1, chunk_2])
    assert "chunk-1" in context
    assert "chunk-2" not in context


def test_qa_service_builds_async_openai_with_base_url(monkeypatch):
    captured: dict[str, object] = {}

    class FakeAsyncOpenAI:
        def __init__(self, *, api_key=None, base_url=None):
            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.chat = SimpleNamespace(completions=SimpleNamespace())

    monkeypatch.setattr("couchvector.services.qa_service.AsyncOpenAI", FakeAsyncOpenAI)
    monkeypatch.setattr("couchvector.services.qa_service.settings.OPENAI_API_KEY", "")
    monkeypatch.setattr(
        "couchvector.services.qa_service.settings.OPENAI_BASE_URL",
        "https://llm.example.com/v1",
    )

    service = QAService(
        db=FakeSession([]),
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )

    assert service.ai_client is not None
    assert captured == {
        "api_key": None,
        "base_url": "https://llm.example.com/v1",
    }


@pytest.mark.asyncio
async def test_answer_question_orchestrates_openai_and_returns_structured_output():
    row = make_doc(
        external_id="blog/facts.md",
        slug="blog/facts",
        title="Facts",
        content="CouchVector indexes CouchDB markdown into pgvector.",
        source="blog",
        similarity=0.93,
    )
    session = FakeSession(rows=[row])
    chunk_id = str(row[0].chunk_id)

    completions = FakeCompletions(
        json.dumps(
            {
                "answer": "CouchVector stores CouchDB-derived chunks in pgvector.",
                "citations": [chunk_id],
                "used_chunk_ids": [chunk_id],
                "confidence_note": "High confidence because one highly similar chunk was used.",
            }
        )
    )
    ai_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = QAService(
        db=session,
        ai_client=ai_client,
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )

    output = await service.answer_question(
        AnswerQuestionInput(question="How does CouchVector store content?")
    )

    assert output.answer.startswith("CouchVector stores")
    assert output.citations == [chunk_id]
    assert output.used_chunk_ids == [chunk_id]
    assert output.source_ids == ["blog"]
    assert "chunk_id=" in completions.kwargs["messages"][1]["content"]


@pytest.mark.asyncio
async def test_answer_question_skips_openai_when_no_chunks():
    completions = FakeCompletions("{}")
    ai_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = QAService(
        db=FakeSession(rows=[]),
        ai_client=ai_client,
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )

    output = await service.answer_question(AnswerQuestionInput(question="Any data?"))

    assert output.used_chunk_ids == []
    assert output.source_ids == []
    assert "not have enough relevant context" in output.answer
    assert completions.calls == 0


@pytest.mark.asyncio
async def test_answer_question_applies_source_filter_before_synthesis():
    blog = make_doc(
        external_id="blog/post.md",
        slug="blog/post",
        title="Blog Post",
        content="Blog-only fact.",
        source="blog",
        similarity=0.89,
    )
    kb = make_doc(
        external_id="kb/note.md",
        slug="kb/note",
        title="KB Note",
        content="KB-only fact.",
        source="kb",
        similarity=0.87,
    )
    chunk_id = str(kb[0].chunk_id)
    completions = FakeCompletions(
        json.dumps(
            {
                "answer": "The answer is from KB.",
                "citations": [chunk_id],
                "used_chunk_ids": [chunk_id],
            }
        )
    )
    ai_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = QAService(
        db=FakeSession(rows=[blog, kb]),
        ai_client=ai_client,
        embed_text_fn=lambda _q: [0.0] * 1536,
        doc_model=FakeDocModel,
    )

    output = await service.answer_question(
        AnswerQuestionInput(question="Which source?", source_ids=["kb"])
    )

    prompt = completions.kwargs["messages"][1]["content"]
    assert "KB Note" in prompt
    assert "Blog Post" not in prompt
    assert output.source_ids == ["kb"]


@pytest.mark.asyncio
async def test_answer_question_uses_injected_retrieval_service():
    retrieval = FakeRetrievalService(
        chunks=[
            RetrievedChunk(
                chunk_id="chunk-x",
                external_id="blog/x.md",
                source_id="blog",
                slug="blog/x",
                title="X",
                content="X content",
                similarity=0.88,
            )
        ]
    )
    completions = FakeCompletions(
        json.dumps(
            {
                "answer": "From injected retrieval.",
                "citations": ["chunk-x"],
                "used_chunk_ids": ["chunk-x"],
            }
        )
    )
    ai_client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    service = QAService(
        retrieval_service=retrieval,
        ai_client=ai_client,
    )

    output = await service.answer_question(AnswerQuestionInput(question="Where from?"))

    assert output.answer == "From injected retrieval."
    assert retrieval.calls[0]["query"] == "Where from?"
