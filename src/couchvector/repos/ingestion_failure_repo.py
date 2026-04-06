from sqlalchemy.orm import Session

from couchvector.models.ingestion_failure import IngestionFailure


class IngestionFailureRepo:
    """Persistence helper for worker-side ingestion failures."""

    def __init__(self, db: Session):
        self.db = db

    def record_failure(
        self,
        *,
        consumer_name: str,
        source_id: str | None,
        external_id: str | None,
        seq: str | None,
        error_code: str | None,
        error_message: str,
        payload: dict,
    ) -> IngestionFailure:
        failure = IngestionFailure(
            consumer_name=consumer_name,
            source_id=source_id,
            external_id=external_id,
            seq=seq,
            error_code=error_code,
            error_message=error_message,
            payload=payload,
        )
        self.db.add(failure)
        self.db.commit()
        return failure
