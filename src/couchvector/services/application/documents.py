from typing import Any

from sqlalchemy.orm import Session

from couchvector.models.doc import Doc
from couchvector.schemas.mcp import DocumentDetail
from couchvector.services.source_registry import infer_source_id


class DocumentsService:
    def __init__(self, db: Session, doc_model: type[Doc] = Doc) -> None:
        self.db = db
        self.doc_model = doc_model

    def get_document(self, external_id: str) -> DocumentDetail | None:
        rows = (
            self.db.query(self.doc_model)
            .filter(self.doc_model.document_id == external_id)
            .all()
        )
        if not rows:
            return None

        first = rows[0]
        metadata = dict(getattr(first, "doc_metadata", {}) or {})
        source_id = str(
            metadata.get("source")
            or infer_source_id(path=first.slug, external_id=first.document_id)
            or "unknown"
        )
        ordered_rows = sorted(rows, key=self._chunk_order)

        return DocumentDetail(
            external_id=str(first.document_id),
            source_id=source_id,
            slug=first.slug,
            title=first.title,
            content="\n\n".join(
                (row.content or "").strip() for row in ordered_rows
            ).strip(),
            canonical_url=metadata.get("canonical_url"),
            metadata=metadata,
        )

    def _chunk_order(self, row: Doc) -> int:
        metadata: dict[str, Any] = row.doc_metadata or {}
        order = metadata.get("order")
        try:
            return int(order)
        except (TypeError, ValueError):
            return 0
