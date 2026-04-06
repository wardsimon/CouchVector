from sqlalchemy.orm import Session

from couchvector.db.couchdb import get_couch
from couchvector.services.docs_ingester import ingest_doc
from couchvector.services.source_registry import get_source_prefix
from couchvector.settings import settings


class IngestionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def reingest_source(
        self,
        source_id: str,
        *,
        dry_run: bool = False,
    ) -> dict[str, str | int | bool]:
        couch_db, parser = get_couch()
        prefix = self._resolve_source_prefix(source_id)
        all_docs = [row.get("doc", row) for row in couch_db.all(include_docs=True)]

        matched = [
            doc
            for doc in all_docs
            if doc.get("type") == "plain" and (doc.get("path", "")).startswith(prefix)
        ]
        if dry_run:
            return {
                "source_id": source_id,
                "matched": len(matched),
                "ingested": 0,
                "dry_run": True,
            }

        ingested = 0
        for doc in matched:
            if ingest_doc(self.db, doc, parser=parser) is not None:
                ingested += 1

        return {
            "source_id": source_id,
            "matched": len(matched),
            "ingested": ingested,
            "dry_run": False,
        }

    def _resolve_source_prefix(self, source_id: str) -> str:
        return get_source_prefix(source_id, settings_obj=settings)
