from fastapi.testclient import TestClient

from couchvector.main import app
from couchvector.routers import rag as rag_router
from couchvector.security import API_KEY_NAME
from couchvector.settings import Settings


def test_root_endpoint():
    with TestClient(app) as client:
        res = client.get("/")
        assert res.status_code == 200
        assert res.json() == {"message": "CouchVector API is running"}


def test_rag_routes_require_api_key(monkeypatch):
    import couchvector.security as security

    monkeypatch.setattr(security, "settings", Settings(COUCHVECTOR_API_KEY="secret"))

    class FakeRagService:
        def get_relevant_documents(self, query: str, limit: int, threshold: float):
            return []

    original_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[rag_router.get_rag_service] = lambda: FakeRagService()
    try:
        with TestClient(app) as client:
            res = client.get("/query", params={"q": "hi"})
            assert res.status_code == 403

            res = client.get(
                "/query", params={"q": "hi"}, headers={API_KEY_NAME: "secret"}
            )
            assert res.status_code == 200
            assert res.json() == []
    finally:
        app.dependency_overrides = original_overrides
