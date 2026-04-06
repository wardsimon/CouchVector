from collections.abc import Callable

from couchvector.agents.qa_agent import QaDependencies
from couchvector.agents.qa_agent import answer_question as run_qa_agent
from couchvector.db.postgres.base import SessionLocal
from couchvector.interfaces.mcp.auth import enforce_source_scope, resolve_caller_scope
from couchvector.schemas.mcp import (
    DocumentDetail,
    GetRelatedChunksInput,
    ReingestSourceInput,
    SearchDocumentsInput,
    SearchDocumentsResult,
    SourceSummary,
)
from couchvector.schemas.qa import AnswerQuestionInput, AnswerQuestionOutput
from couchvector.services.application.documents import DocumentsService
from couchvector.services.application.ingestion import IngestionService
from couchvector.services.application.retrieval import RetrievalService
from couchvector.services.application.sources import SourcesService
from couchvector.services.qa_service import QAService


class MCPTools:
    def __init__(self, session_factory: Callable = SessionLocal):
        self.session_factory = session_factory

    def list_sources(self, *, caller_id: str | None = None) -> list[SourceSummary]:
        scope = resolve_caller_scope(caller_id)
        with self.session_factory() as db:
            rows = SourcesService(db).list_sources()

        if scope.allowed_sources:
            rows = [row for row in rows if row.source_id in scope.allowed_sources]
        return rows

    def search_documents(
        self,
        *,
        query: str,
        source_ids: list[str] | None = None,
        limit: int = 10,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> list[SearchDocumentsResult]:
        scope = resolve_caller_scope(caller_id)
        scoped_sources = enforce_source_scope(scope, source_ids)
        request = SearchDocumentsInput(
            query=query,
            source_ids=scoped_sources,
            limit=limit,
            threshold=threshold,
        )
        with self.session_factory() as db:
            return RetrievalService(db).search_documents(request)

    def get_document(
        self,
        *,
        external_id: str,
        caller_id: str | None = None,
    ) -> DocumentDetail | None:
        scope = resolve_caller_scope(caller_id)
        with self.session_factory() as db:
            doc = DocumentsService(db).get_document(external_id)

        if doc is None:
            return None
        if scope.allowed_sources and doc.source_id not in scope.allowed_sources:
            raise PermissionError(
                f"Caller is not allowed to access source '{doc.source_id}'"
            )
        return doc

    def get_related_chunks(
        self,
        *,
        external_id: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> list[SearchDocumentsResult]:
        scope = resolve_caller_scope(caller_id)
        scoped_sources = enforce_source_scope(scope, source_ids)
        request = GetRelatedChunksInput(
            external_id=external_id,
            source_ids=scoped_sources,
            limit=limit,
            threshold=threshold,
        )
        with self.session_factory() as db:
            documents_service = DocumentsService(db)
            doc = documents_service.get_document(external_id)
            if doc is None:
                return []
            retrieval = RetrievalService(db)
            return retrieval.get_related_chunks(
                request,
                document_content=doc.content,
                document_title=doc.title,
            )

    def reingest_source(
        self,
        *,
        source_id: str,
        dry_run: bool = False,
        caller_id: str | None = None,
    ) -> dict:
        scope = resolve_caller_scope(caller_id)
        if not scope.can_reingest:
            raise PermissionError("Caller is not allowed to run reingest_source")
        enforce_source_scope(scope, [source_id])
        request = ReingestSourceInput(source_id=source_id, dry_run=dry_run)

        with self.session_factory() as db:
            return IngestionService(db).reingest_source(
                request.source_id,
                dry_run=request.dry_run,
            )

    async def answer_question(
        self,
        *,
        question: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
        caller_id: str | None = None,
    ) -> AnswerQuestionOutput:
        scope = resolve_caller_scope(caller_id)
        scoped_sources = enforce_source_scope(scope, source_ids)
        request = AnswerQuestionInput(
            question=question,
            source_ids=scoped_sources,
            limit=limit,
            threshold=threshold,
        )
        with self.session_factory() as db:
            qa_service = QAService(db=db)
            return await run_qa_agent(request, QaDependencies(qa_service=qa_service))
