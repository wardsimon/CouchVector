import pytest

from couchvector.interfaces.mcp.tools import MCPTools
from couchvector.schemas.mcp import DocumentDetail, SearchDocumentsResult, SourceSummary
from couchvector.schemas.qa import AnswerQuestionOutput


class DummySessionContext:
    def __enter__(self):
        return object()

    def __exit__(self, exc_type, exc, tb):
        return False


def session_factory():
    return DummySessionContext()


def test_list_sources_filters_by_scope(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module
    import couchvector.interfaces.mcp.tools as tools_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "blog")

    class FakeSourcesService:
        def __init__(self, _db):
            pass

        def list_sources(self):
            return [
                SourceSummary(source_id="blog", kind="x", public=True),
                SourceSummary(source_id="kb", kind="x", public=False),
            ]

    monkeypatch.setattr(tools_module, "SourcesService", FakeSourcesService)
    tools = MCPTools(session_factory=session_factory)

    results = tools.list_sources()

    assert [row.source_id for row in results] == ["blog"]


def test_search_documents_rejects_disallowed_sources(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "blog")
    tools = MCPTools(session_factory=session_factory)

    with pytest.raises(PermissionError):
        tools.search_documents(query="hello", source_ids=["kb"])


def test_get_document_rejects_source_outside_scope(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module
    import couchvector.interfaces.mcp.tools as tools_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "blog")

    class FakeDocumentsService:
        def __init__(self, _db):
            pass

        def get_document(self, _external_id):
            return DocumentDetail(
                external_id="kb/note.md",
                source_id="kb",
                title="KB Note",
                content="secret",
            )

    monkeypatch.setattr(tools_module, "DocumentsService", FakeDocumentsService)
    tools = MCPTools(session_factory=session_factory)

    with pytest.raises(PermissionError):
        tools.get_document(external_id="kb/note.md")


def test_reingest_source_requires_permission(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "blog,kb")
    monkeypatch.setattr(auth_module.settings, "MCP_CAN_REINGEST", False)
    tools = MCPTools(session_factory=session_factory)

    with pytest.raises(PermissionError):
        tools.reingest_source(source_id="blog")


def test_search_documents_returns_structured_results(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module
    import couchvector.interfaces.mcp.tools as tools_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "blog,kb")

    class FakeRetrievalService:
        def __init__(self, _db):
            pass

        def search_documents(self, _request):
            return [
                SearchDocumentsResult(
                    external_id="blog/one.md",
                    source_id="blog",
                    title="One",
                    similarity=0.9,
                )
            ]

    monkeypatch.setattr(tools_module, "RetrievalService", FakeRetrievalService)
    tools = MCPTools(session_factory=session_factory)

    rows = tools.search_documents(query="one")

    assert len(rows) == 1
    assert rows[0].external_id == "blog/one.md"


@pytest.mark.asyncio
async def test_answer_question_returns_structured_output(monkeypatch):
    import couchvector.interfaces.mcp.auth as auth_module
    import couchvector.interfaces.mcp.tools as tools_module

    monkeypatch.setattr(auth_module.settings, "MCP_ALLOWED_SOURCES", "guide,notes")

    class FakeQaService:
        def __init__(self, db=None):
            self.db = db

    async def fake_run_qa_agent(request, _deps):
        return AnswerQuestionOutput(
            answer=f"QA: {request.question}",
            citations=["chunk-7"],
            used_chunk_ids=["chunk-7"],
            source_ids=request.source_ids or [],
        )

    monkeypatch.setattr(tools_module, "QAService", FakeQaService)
    monkeypatch.setattr(tools_module, "run_qa_agent", fake_run_qa_agent)
    tools = MCPTools(session_factory=session_factory)

    result = await tools.answer_question(
        question="Explain the guide",
        source_ids=["guide"],
    )

    assert result.answer == "QA: Explain the guide"
    assert result.source_ids == ["guide"]
