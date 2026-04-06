from collections.abc import Callable

from sqlalchemy.orm import Session

from couchvector.models.doc import Doc
from couchvector.schemas.mcp import (
    GetRelatedChunksInput,
    SearchDocumentsInput,
    SearchDocumentsResult,
)
from couchvector.schemas.qa import RetrievedChunk
from couchvector.services.source_registry import infer_source_id
from couchvector.services.text_embedder import embed_text


class RetrievalService:
    def __init__(
        self,
        db: Session,
        embed_text_fn: Callable[[str], object] = embed_text,
        doc_model: type[Doc] = Doc,
    ) -> None:
        self.db = db
        self.embed_text_fn = embed_text_fn
        self.doc_model = doc_model or Doc

    def search_documents(
        self, request: SearchDocumentsInput
    ) -> list[SearchDocumentsResult]:
        chunks = self.retrieve_chunks(
            query=request.query,
            source_ids=request.source_ids,
            limit=request.limit * 3,
            threshold=request.threshold,
            candidate_limit=request.limit * 3,
        )
        results = [
            SearchDocumentsResult(
                external_id=chunk.external_id,
                source_id=chunk.source_id,
                slug=chunk.slug,
                title=chunk.title,
                summary=chunk.metadata.get("summary"),
                similarity=chunk.similarity,
                canonical_url=chunk.canonical_url,
                metadata=chunk.metadata,
            )
            for chunk in chunks
        ]
        results = self._dedupe_by_external_id(results)
        results.sort(key=lambda row: row.similarity, reverse=True)
        return results[: request.limit]

    def retrieve_chunks(
        self,
        *,
        query: str,
        source_ids: list[str] | None = None,
        limit: int = 8,
        threshold: float = 0.25,
        candidate_limit: int | None = None,
    ) -> list[RetrievedChunk]:
        embedding = self.embed_text_fn(query)
        if not embedding or len(embedding) != 1536:
            raise ValueError("Invalid embedding for query")

        distance = self.doc_model.embedding.cosine_distance(embedding)
        similarity = (1 - distance).label("similarity")
        query_limit = candidate_limit if candidate_limit is not None else (limit * 3)
        rows = (
            self.db.query(self.doc_model, similarity)
            .filter(self.doc_model.embedding.isnot(None))
            .filter(similarity >= threshold)
            .order_by(similarity.desc())
            .limit(query_limit)
            .all()
        )
        chunks = [self._to_chunk(doc, float(sim)) for doc, sim in rows]
        chunks = self._filter_chunks_by_sources(chunks, source_ids)
        chunks = self._dedupe_chunks(chunks)
        chunks.sort(key=lambda chunk: chunk.similarity, reverse=True)
        return chunks[:limit]

    def get_related_chunks(
        self,
        request: GetRelatedChunksInput,
        *,
        document_content: str | None,
        document_title: str | None,
    ) -> list[SearchDocumentsResult]:
        seed_text = " ".join(
            part.strip()
            for part in [document_title or "", (document_content or "")[:1000]]
            if part and part.strip()
        )
        if not seed_text:
            return []

        search_request = SearchDocumentsInput(
            query=seed_text,
            source_ids=request.source_ids,
            limit=request.limit + 1,
            threshold=request.threshold,
        )
        candidates = self.search_documents(search_request)
        related = [row for row in candidates if row.external_id != request.external_id]
        return related[: request.limit]

    def _to_chunk(self, doc: Doc, similarity: float) -> RetrievedChunk:
        metadata = dict(getattr(doc, "doc_metadata", {}) or {})
        source_id = str(
            metadata.get("source")
            or infer_source_id(path=doc.slug, external_id=doc.document_id)
            or "unknown"
        )
        canonical_url = metadata.get("canonical_url")

        return RetrievedChunk(
            chunk_id=str(getattr(doc, "chunk_id", None) or doc.id),
            external_id=str(doc.document_id),
            source_id=source_id,
            slug=doc.slug,
            title=doc.title,
            content=doc.content or "",
            similarity=max(0.0, min(1.0, round(similarity, 4))),
            canonical_url=canonical_url,
            metadata=metadata,
        )

    def _filter_chunks_by_sources(
        self, rows: list[RetrievedChunk], source_ids: list[str] | None
    ) -> list[RetrievedChunk]:
        if not source_ids:
            return rows
        allowed = set(source_ids)
        return [row for row in rows if row.source_id in allowed]

    def _dedupe_chunks(self, rows: list[RetrievedChunk]) -> list[RetrievedChunk]:
        deduped: dict[tuple[str, str], RetrievedChunk] = {}
        for row in rows:
            signature = " ".join((row.content or "").split()).strip().lower()
            key = (row.external_id, signature)
            existing = deduped.get(key)
            if existing is None or row.similarity > existing.similarity:
                deduped[key] = row
        return list(deduped.values())

    def _dedupe_by_external_id(
        self, rows: list[SearchDocumentsResult]
    ) -> list[SearchDocumentsResult]:
        deduped: dict[str, SearchDocumentsResult] = {}
        for row in rows:
            existing = deduped.get(row.external_id)
            if existing is None or row.similarity > existing.similarity:
                deduped[row.external_id] = row
        return list(deduped.values())
