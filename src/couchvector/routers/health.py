from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from couchvector.db.postgres.base import get_db

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def health_live():
    return {"status": "ok"}


@router.get("/ready")
def health_ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database readiness check failed: {exc.__class__.__name__}",
        ) from exc

    return {"status": "ok", "checks": {"postgres": "ok"}}
