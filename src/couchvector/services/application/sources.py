from sqlalchemy.orm import Session

from couchvector.models.doc import Doc
from couchvector.schemas.mcp import SourceSummary


class SourcesService:
    def __init__(self, db: Session, doc_model=Doc):
        self.db = db
        self.doc_model = doc_model

    def list_sources(self) -> list[SourceSummary]:
        rows = self.db.query(self.doc_model).all()
        discovered = {
            str((row.doc_metadata or {}).get("source"))
            for row in rows
            if (row.doc_metadata or {}).get("source")
        }

        result: dict[str, SourceSummary] = {}
        for source_id in discovered:
            result[source_id] = SourceSummary(
                source_id=source_id,
                kind="couchdb-prefix",
                searchable=True,
                visible_in_chat=True,
                public=False,
            )
        return [result[k] for k in sorted(result.keys())]
