import logging

from fastapi import Depends, FastAPI

from couchvector.routers import health, images, rag
from couchvector.security import get_api_key
from couchvector.settings import settings

logging.basicConfig(
    level=getattr(logging, settings.logging.level.upper()),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="CouchVector API", description="CouchDB Vector Ingestion and Retrieval"
)
app.include_router(health.router)
app.include_router(images.router)
app.include_router(rag.router, dependencies=[Depends(get_api_key)])


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "CouchVector API is running"}
