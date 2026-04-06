import json
import logging
import threading
from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy.orm import Session

from couchvector.db.couchdb import get_couch
from couchvector.db.postgres.base import SessionLocal
from couchvector.models.doc import Doc
from couchvector.repos.ingestion_failure_repo import IngestionFailureRepo
from couchvector.repos.last_seq_repo import LastSeqRepo
from couchvector.services.docs_ingester import ingest_doc
from couchvector.services.source_registry import infer_source_id
from couchvector.settings import settings

logger = logging.getLogger(__name__)

STOP_LISTENER_EVENT = threading.Event()  # thread-safe shutdown signal


def listen_changes() -> None:
    logger.info("CouchDB listener thread started")
    backoff = settings.runtime.worker.reconnect_initial_seconds

    while not STOP_LISTENER_EVENT.is_set():
        try:
            _couch_db, couch_parser = get_couch()
            with SessionLocal() as db_session:
                seq_repo = LastSeqRepo(db_session)
                failure_repo = IngestionFailureRepo(db_session)
                last_seq = seq_repo.get_last_seq()
                url = (
                    f"{settings.couchdb.url}/{settings.couchdb.database}/_changes"
                    f"?feed=continuous&include_docs=true&since={last_seq}&heartbeat=true"
                )
                logger.info(f"Connecting to CouchDB _changes since ({last_seq})...")

                with httpx.stream(
                    "GET",
                    url,
                    timeout=httpx.Timeout(
                        connect=5.0, read=None, write=None, pool=None
                    ),
                ) as response:
                    logger.info("Connected, waiting for changes...")
                    backoff = 1  # reset backoff after successful connection

                    for line in response.iter_lines():
                        if STOP_LISTENER_EVENT.is_set():
                            logger.info("Listener stopping...")
                            return

                        # skip heartbeat or empty lines
                        line = line.strip()
                        if not line:
                            continue

                        try:
                            change = json.loads(line)
                            processed = handle_change(
                                change=change,
                                db_session=db_session,
                                parser=couch_parser,
                                seq_repo=seq_repo,
                                failure_repo=failure_repo,
                                consumer_name=settings.runtime.worker.consumer_name,
                            )
                            if processed and change.get("seq") is not None:
                                last_seq = change.get("seq", last_seq)
                        except json.JSONDecodeError:
                            logger.warning(f"Skipping invalid JSON line: {line}")
                        except Exception as e:
                            logger.error(f"Error processing change: {e}")

        except httpx.RequestError as e:
            logger.error(f"HTTP connection error: {e}")
        except Exception as e:
            logger.error(f"Unexpected listener error: {e}")

        # Reconnect with exponential backoff
        if not STOP_LISTENER_EVENT.is_set():
            logger.info(f"Reconnecting in {backoff} seconds...")
            STOP_LISTENER_EVENT.wait(backoff)
            backoff = min(
                backoff * 2,
                settings.runtime.worker.reconnect_max_seconds,
            )


def handle_change(
    *,
    change: dict[str, Any],
    db_session: Session,
    parser: object,
    seq_repo: LastSeqRepo,
    failure_repo: IngestionFailureRepo,
    consumer_name: str = "default-worker",
    ingest_fn: Callable[..., str | None] = ingest_doc,
    doc_model: type[Doc] = Doc,
) -> bool:
    seq = change.get("seq")
    source_id = _extract_source_id(change)
    external_id = (change.get("doc") or {}).get("_id") or change.get("id")

    try:
        process_change(
            change,
            db_session,
            parser,
            ingest_fn=ingest_fn,
            doc_model=doc_model,
        )
        if seq is not None:
            seq_repo.update_last_seq(str(seq))
        return True
    except Exception as exc:
        db_session.rollback()
        logger.error(
            "Error processing change id=%s seq=%s: %s",
            external_id,
            seq,
            exc,
            exc_info=True,
        )
        try:
            failure_repo.record_failure(
                consumer_name=consumer_name,
                source_id=source_id,
                external_id=external_id,
                seq=str(seq) if seq is not None else None,
                error_code=exc.__class__.__name__,
                error_message=str(exc),
                payload=change,
            )
        except Exception:
            logger.error(
                "Failed to persist ingestion failure id=%s seq=%s",
                external_id,
                seq,
                exc_info=True,
            )
        return False


def process_change(
    change: dict[str, Any],
    db_session: Session,
    parser: object,
    *,
    ingest_fn: Callable[..., str | None] = ingest_doc,
    doc_model: type[Doc] = Doc,
) -> None:
    """Process a single CouchDB change entry"""
    doc = change.get("doc")
    if not doc:
        logger.debug(f"No doc in change {change.get('id')}")
        return

    doc_id = doc.get("_id")
    if doc.get("deleted", False):
        # Delete from Postgres
        deleted_count = (
            db_session.query(doc_model).filter(doc_model.document_id == doc_id).delete()
        )
        db_session.commit()
        logger.info(f"Deleted {deleted_count} chunks for doc {doc_id}")
        return

    if doc.get("type") != "plain":
        logger.debug(f"Skipping non-plain doc {doc['_id']}")
        return

    if not (doc.get("path") or doc.get("_id")):
        logger.debug("Skipping plain doc without path or id %s", doc["_id"])
        return

    ingest_fn(db_session, doc, parser=parser)


def _extract_source_id(change: dict[str, Any]) -> str | None:
    doc = change.get("doc") or {}
    return infer_source_id(path=doc.get("path"), external_id=doc.get("_id"))


def start_listener() -> threading.Thread:
    """Start listener in a daemon thread"""
    thread = threading.Thread(
        target=listen_changes, daemon=True, name="CouchDBListener"
    )
    thread.start()
    logger.info("CouchDB listener started in background thread")
    return thread


def stop_listener() -> None:
    """Signal listener to stop"""
    STOP_LISTENER_EVENT.set()
    logger.info("CouchDB listener stopping...")
