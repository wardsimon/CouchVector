import uuid

from sqlalchemy import JSON, Column, DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID

from couchvector.db.postgres.base import Base


class IngestionFailure(Base):
    __tablename__ = "ingestion_failures"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    consumer_name = Column(String(120), nullable=False, index=True)
    source_id = Column(Text, nullable=True)
    external_id = Column(Text, nullable=True)
    seq = Column(String(255), nullable=True)
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=False)
    payload = Column(JSON, nullable=False)
    retry_count = Column(Integer, nullable=False, server_default="0")
    status = Column(String(32), nullable=False, server_default="open", index=True)
    first_seen_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
